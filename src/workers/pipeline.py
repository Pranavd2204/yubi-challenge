import threading
import time
from contextlib import contextmanager, suppress
from datetime import UTC, datetime

import redis
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai_analyzer.analyzer import AIContextualAnalyzer
from src.ai_analyzer.config import load_ai_model_config
from src.core.config import get_settings
from src.core.events import live_event_bus
from src.core.invariants import assert_valid_status_transition
from src.core.logging import get_logger
from src.core.metrics import (
    AUDIT_LATENCY_SECONDS,
    CALLS_PROCESSED_TOTAL,
    VIOLATIONS_DETECTED_TOTAL,
)
from src.decision_engine.engine import SafetyDecisionEngine
from src.models.db import AuditResult, Call
from src.persistence.repositories import CallRepository
from src.policy_engine.engine import DeterministicPolicyEngine
from src.policy_engine.loader import get_active_policies, sync_policies_to_db

logger = get_logger(__name__)

_LOCAL_LOCKS: dict[str, threading.Lock] = {}
_LOCAL_LOCKS_GUARD = threading.Lock()


def _get_local_lock(call_id: str) -> threading.Lock:
    with _LOCAL_LOCKS_GUARD:
        if call_id not in _LOCAL_LOCKS:
            _LOCAL_LOCKS[call_id] = threading.Lock()
        return _LOCAL_LOCKS[call_id]


@contextmanager
def acquire_call_lock(call_id: str):
    """Acquire distributed Redis lock when available, always paired with a local thread lock."""
    settings = get_settings()
    local_lock = _get_local_lock(call_id)
    local_lock.acquire()

    redis_lock = None
    try:
        if not settings.celery_task_always_eager:
            try:
                client = redis.Redis.from_url(
                    settings.redis_url, socket_connect_timeout=0.3, socket_timeout=0.3
                )
                redis_lock = client.lock(
                    f"yubi:audit_lock:{call_id}",
                    timeout=settings.audit_lock_ttl_seconds,
                    blocking_timeout=5.0,
                )
                redis_lock.acquire(blocking=True)
            except Exception:
                # Fallback to local lock + DB row lock if Redis is unreachable
                redis_lock = None
        yield
    finally:
        if redis_lock is not None:
            with suppress(Exception):
                redis_lock.release()
        local_lock.release()


def run_audit_pipeline(
    db: Session,
    call_id: str,
    *,
    actor: str = "celery_worker",
    ai_analyzer: AIContextualAnalyzer | None = None,
) -> AuditResult:
    """
    Execute the end-to-end deterministic + AI + safety decision pipeline for a single call.
    Safe against duplicate executions and concurrent worker invocations (Invariants 2 & 8).
    """
    start = time.perf_counter()

    with acquire_call_lock(call_id):
        repo = CallRepository(db)
        call = db.get(Call, call_id)
        if call is None:
            raise LookupError(f"Call {call_id} not found for audit.")

        existing_audit = db.scalar(
            select(AuditResult).where(AuditResult.call_id == call_id)
        )
        if existing_audit is not None and existing_audit.audit_status != "FAILED":
            repo.record_audit_trail(
                call_id,
                "IDEMPOTENT_REPLAY_SKIPPED",
                actor,
                {"existing_audit_id": existing_audit.id},
            )
            return existing_audit

        # Ensure policies exist in DB
        active_policies = get_active_policies(db)
        if not active_policies:
            sync_policies_to_db(db)
            active_policies = get_active_policies(db)

        assert_valid_status_transition(call.status, "PROCESSING")
        call.status = "PROCESSING"
        call.version += 1
        call.updated_at = datetime.now(UTC)
        db.commit()

        live_event_bus.publish(
            "EVALUATING",
            {
                "call_id": call_id,
                "org_id": call.org_id,
                "agent_id": call.agent_id,
                "is_simulated": call.is_simulated,
                "status": "PROCESSING",
            },
        )

        trail_events: list[tuple[str, str, dict]] = [
            ("WORKER_STARTED", actor, {"call_version": call.version})
        ]

        # 1. Deterministic Policy Engine
        det_engine = DeterministicPolicyEngine.from_db(db)
        det_findings, policy_versions_snapshot, bundle_version = det_engine.evaluate(
            call.transcript_turns
        )
        trail_events.append(
            (
                "DETERMINISTIC_RULES_EVALUATED",
                "deterministic_engine",
                {
                    "policies_evaluated": len(policy_versions_snapshot),
                    "findings_count": len(det_findings),
                    "bundle_version": bundle_version,
                },
            )
        )

        # 2. AI Contextual Analyzer
        analyzer = ai_analyzer or AIContextualAnalyzer(load_ai_model_config())
        ai_findings, ai_meta, ai_validation = analyzer.analyze(
            call.transcript_turns, active_policies
        )
        trail_events.append(
            (
                "AI_ANALYSIS_FALLBACK" if ai_meta.fallback_used else "AI_ANALYSIS_COMPLETED",
                "ai_contextual_analyzer",
                {
                    "provider": ai_meta.provider,
                    "model_name": ai_meta.model_name,
                    "model_version": ai_meta.model_version,
                    "fallback_used": ai_meta.fallback_used,
                    "fallback_reason": ai_meta.fallback_reason,
                    "valid_findings_count": len(ai_findings),
                    "rejected_outputs_count": ai_validation.rejected_count,
                    "rejection_reasons": ai_validation.rejection_reasons,
                    "inference_latency_ms": ai_meta.inference_latency_ms,
                },
            )
        )

        # 3. Safety Decision Engine
        decision_engine = SafetyDecisionEngine(
            uncertain_floor=analyzer.config.thresholds.uncertain_confidence
        )
        decision = decision_engine.decide(
            deterministic_findings=det_findings,
            ai_findings=ai_findings,
            ai_meta=ai_meta,
            ai_rejected_count=ai_validation.rejected_count,
        )
        trail_events.append(
            (
                "DECISION_FINALIZED",
                "safety_decision_engine",
                {
                    "audit_status": decision.audit_status.value,
                    "final_severity": decision.final_severity.value,
                    "requires_manual_review": decision.requires_manual_review,
                    "violations_persisted": len(decision.violations),
                    "rule_applied": decision.decision_summary["decision_rule_applied"],
                },
            )
        )

        total_latency_ms = round((time.perf_counter() - start) * 1000.0, 3)

        audit_row = repo.persist_audit_outcome(
            call_id=call_id,
            audit_status=decision.audit_status.value,
            final_severity=decision.final_severity.value,
            risk_score=decision.risk_score,
            risk_breakdown=decision.risk_breakdown,
            requires_manual_review=decision.requires_manual_review,
            policy_bundle_version=bundle_version,
            policy_versions_snapshot=policy_versions_snapshot,
            ai_model_name=ai_meta.model_name,
            ai_model_version=ai_meta.model_version,
            ai_provider=ai_meta.provider,
            ai_fallback_used=ai_meta.fallback_used,
            processing_latency_ms=total_latency_ms,
            decision_summary=decision.decision_summary,
            violations_payload=decision.violations,
            trail_events=trail_events,
        )

        event_name = (
            "CRITICAL_VIOLATION"
            if decision.final_severity.value == "CRITICAL"
            else "VIOLATION_DETECTED"
            if decision.audit_status.value != "PASS"
            else "SAFE"
        )
        live_event_bus.publish(
            event_name,
            {
                "call_id": call_id,
                "org_id": call.org_id,
                "agent_id": call.agent_id,
                "is_simulated": call.is_simulated,
                "audit_status": decision.audit_status.value,
                "final_severity": decision.final_severity.value,
                "risk_score": decision.risk_score,
                "violation_count": len(decision.violations),
                "latency_ms": total_latency_ms,
            },
        )

        CALLS_PROCESSED_TOTAL.labels(audit_status=decision.audit_status.value).inc()
        AUDIT_LATENCY_SECONDS.observe(total_latency_ms / 1000.0)
        for v in decision.violations:
            VIOLATIONS_DETECTED_TOTAL.labels(
                severity=v["severity"],
                detection_method=v["detection_method"],
                finding_status=v["finding_status"],
            ).inc()

        return audit_row
