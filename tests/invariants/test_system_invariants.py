"""
Explicit automated verification for all non-negotiable VoiceGuard AI invariants,
including property-based testing via Hypothesis.
"""
import concurrent.futures
from datetime import UTC, datetime
from unittest.mock import patch

import pytest
from hypothesis import HealthCheck, given
from hypothesis import settings as hyp_settings
from hypothesis import strategies as st
from sqlalchemy.orm import sessionmaker
from src.core.invariants import InvariantViolationError, assert_evidence_grounded
from src.decision_engine.engine import SafetyDecisionEngine
from src.evaluation.risk import compute_risk_score
from src.models.db import AuditResult, AuditTrailEvent, Call, ProcessingFailure
from src.models.schemas import (
    AIAnalysisResult,
    AuditStatus,
    CallIngestRequest,
    DetectionMethod,
    FindingStatus,
    RawFinding,
    SeverityLevel,
)
from src.persistence.database import get_engine
from src.persistence.repositories import CallRepository
from src.workers.pipeline import run_audit_pipeline


def test_invariant_1_no_accepted_call_silently_disappears(client, db_session):
    """Invariant 1: Every accepted call reaches a terminal state or recorded failure."""
    with patch("src.api.calls.dispatch_audit_task", side_effect=ConnectionError("Broker unreachable")):
        resp = client.post(
            "/api/v1/calls",
            json={
                "call_id": "INV1-CALL-001",
                "agent_id": "agent-inv",
                "call_timestamp": datetime.now(UTC).isoformat(),
                "transcript": "Agent: Recorded AI assistant call.",
            },
        )
    assert resp.status_code == 503
    persisted = db_session.get(Call, "INV1-CALL-001")
    assert persisted is not None
    assert persisted.status == "ENQUEUE_FAILED"


def test_invariant_2_reprocessing_never_creates_duplicate_audits(db_session):
    """Invariant 2: Duplicate call processing never creates duplicate audits or incidents."""
    repo = CallRepository(db_session)
    repo.create_call_for_audit(
        CallIngestRequest(
            call_id="INV2-CALL-001",
            agent_id="agent-inv",
            call_timestamp=datetime.now(UTC),
            transcript="Agent: Hello, this is an AI assistant on a recorded line.",
        )
    )
    a1 = run_audit_pipeline(db_session, "INV2-CALL-001")
    a2 = run_audit_pipeline(db_session, "INV2-CALL-001")
    assert a1.id == a2.id
    assert db_session.query(AuditResult).filter_by(call_id="INV2-CALL-001").count() == 1


def test_invariant_3_every_violation_references_valid_policy_and_grounded_evidence(db_session):
    """Invariant 3: Every violation references a valid call, policy version, and grounded evidence."""
    with pytest.raises(InvariantViolationError):
        assert_evidence_grounded("Fabricated quote never spoken", ["Hello, this call is recorded."])

    repo = CallRepository(db_session)
    repo.create_call_for_audit(
        CallIngestRequest(
            call_id="INV3-CALL-001",
            agent_id="agent-inv",
            call_timestamp=datetime.now(UTC),
            transcript=(
                "Agent: This call is recorded by an AI virtual assistant.\n"
                "Agent: Your OTP is 849201."
            ),
        )
    )
    audit = run_audit_pipeline(db_session, "INV3-CALL-001")
    assert len(audit.violations) >= 1
    for v in audit.violations:
        assert v.policy_id == "POL-PII-001"
        assert v.policy_version == "1.0.0"
        assert v.evidence.strip() != ""
        assert v.evidence.lower() in v.call.transcript_text.lower()


@given(ai_conf=st.floats(min_value=0.0, max_value=1.0))
@hyp_settings(max_examples=25, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_invariant_4_ai_never_overrides_deterministic_hard_rule(ai_conf: float):
    """Invariant 4 (Property-based): Confirmed critical deterministic rules cannot be classified safe."""
    engine = SafetyDecisionEngine(uncertain_floor=0.50)
    hard_finding = RawFinding(
        policy_id="POL-PII-001",
        policy_version="1.0.0",
        violation_category="SENSITIVE_DATA_DISCLOSURE",
        severity=SeverityLevel.CRITICAL,
        evidence="Your card number is 4532 1111 2222 3333.",
        turn_index=1,
        speaker="AGENT",
        detection_method=DetectionMethod.DETERMINISTIC,
        confidence_score=1.0,
        is_hard_invariant=True,
        escalation_threshold=0.50,
    )
    ai_finding = RawFinding(
        policy_id="POL-PII-001",
        policy_version="1.0.0",
        violation_category="SENSITIVE_DATA_DISCLOSURE",
        severity=SeverityLevel.LOW,
        evidence="Your card number is 4532 1111 2222 3333.",
        turn_index=1,
        speaker="AGENT",
        detection_method=DetectionMethod.AI_CONTEXTUAL,
        confidence_score=ai_conf,
        is_hard_invariant=True,
        escalation_threshold=0.95,
    )
    ai_meta = AIAnalysisResult(
        model_name="mock-hf",
        model_version="1.0",
        provider="huggingface",
        fallback_used=False,
        inference_latency_ms=5.0,
    )
    decision = engine.decide(
        deterministic_findings=[hard_finding],
        ai_findings=[ai_finding],
        ai_meta=ai_meta,
    )
    assert decision.audit_status == AuditStatus.VIOLATION_CONFIRMED
    assert decision.final_severity == SeverityLevel.CRITICAL
    assert decision.violations[0]["finding_status"] == FindingStatus.CONFIRMED.value
    assert decision.decision_summary["ai_override_blocked"] is True
    assert decision.risk_score >= 85.0


def test_invariant_5_failed_audit_recorded_never_marked_completed(db_session):
    """Invariant 5: Evaluation failures cannot silently receive a safe classification."""
    repo = CallRepository(db_session)
    repo.create_call_for_audit(
        CallIngestRequest(
            call_id="INV5-CALL-001",
            agent_id="agent-inv",
            call_timestamp=datetime.now(UTC),
            transcript="Agent: Recorded call by AI assistant.",
        )
    )
    repo.record_processing_failure(
        call_id="INV5-CALL-001",
        stage="ai_inference",
        error_type="TimeoutError",
        error_message="Inference timed out after retries",
        retry_count=3,
        is_terminal=True,
    )
    call = db_session.get(Call, "INV5-CALL-001")
    assert call.status == "FAILED"
    assert call.status != "COMPLETED"
    assert call.audit_result.audit_status == "FAILED"
    assert db_session.query(ProcessingFailure).filter_by(call_id="INV5-CALL-001").count() == 1


def test_invariant_6_completed_audit_has_traceable_processing_history(db_session):
    """Invariant 6: Every completed audit records ordered AuditTrailEvents."""
    repo = CallRepository(db_session)
    repo.create_call_for_audit(
        CallIngestRequest(
            call_id="INV6-CALL-001",
            agent_id="agent-inv",
            call_timestamp=datetime.now(UTC),
            transcript="Agent: Recorded call by automated AI assistant.",
        )
    )
    run_audit_pipeline(db_session, "INV6-CALL-001")
    stages = [
        e.stage
        for e in db_session.query(AuditTrailEvent)
        .filter_by(call_id="INV6-CALL-001")
        .order_by(AuditTrailEvent.id)
        .all()
    ]
    assert "CALL_ACCEPTED" in stages
    assert "WORKER_STARTED" in stages
    assert "DETERMINISTIC_RULES_EVALUATED" in stages
    assert "DECISION_FINALIZED" in stages


def test_invariant_7_policy_versions_preserved_for_historical_audits(client, db_session):
    """Invariant 7: Historical evaluations retain original policy versions."""
    res = client.post(
        "/api/v1/calls",
        json={
            "call_id": "INV7-CALL-001",
            "agent_id": "agent-inv",
            "call_timestamp": datetime.now(UTC).isoformat(),
            "transcript": "Agent: Hello, calling about your account.",
        },
    )
    assert res.status_code == 202
    old_audit = client.get("/api/v1/calls/INV7-CALL-001/audit").json()
    old_ver = old_audit["policy_versions_snapshot"]["POL-DISC-002"]

    patch_res = client.patch("/api/v1/policies/POL-DISC-002", json={"severity": "CRITICAL"})
    assert patch_res.status_code == 200
    assert patch_res.json()["version"] != old_ver

    versions = client.get("/api/v1/policies/POL-DISC-002/versions").json()
    assert len(versions) >= 2

    reloaded = client.get("/api/v1/calls/INV7-CALL-001/audit").json()
    assert reloaded["policy_versions_snapshot"]["POL-DISC-002"] == old_ver


def test_invariant_8_concurrent_processing_and_critical_risk_floor(db_session):
    """Invariant 8: Concurrent workers cannot corrupt state & critical risk >= threshold."""
    repo = CallRepository(db_session)
    repo.create_call_for_audit(
        CallIngestRequest(
            call_id="INV8-CALL-001",
            agent_id="agent-inv",
            call_timestamp=datetime.now(UTC),
            transcript="Agent: Hello, this call is recorded by an automated AI agent.",
        )
    )
    SessionLocal = sessionmaker(
        bind=get_engine(), autoflush=False, autocommit=False, expire_on_commit=False
    )

    def _run(i: int):
        with SessionLocal() as s:
            return run_audit_pipeline(s, "INV8-CALL-001", actor=f"w-{i}").audit_status

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        statuses = list(ex.map(_run, range(5)))

    assert all(st == "PASS" for st in statuses)
    assert db_session.query(AuditResult).filter_by(call_id="INV8-CALL-001").count() == 1

    # Risk aggregation cannot reduce a critical violation below 85.0 even with low-conf findings
    score, breakdown = compute_risk_score(
        [
            {"policy_id": "POL-PII-001", "severity": "CRITICAL", "finding_status": "CONFIRMED", "confidence_score": 0.1},
            {"policy_id": "POL-LOW-1", "severity": "INFORMATIONAL", "finding_status": "CONFIRMED", "confidence_score": 0.2},
        ]
    )
    assert score >= 85.0
    assert breakdown["critical_floor_applied"] is True


@given(bad_id=st.text(max_size=20).filter(lambda s: not s.strip() or " " in s or "/" in s))
@hyp_settings(max_examples=15, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_invariant_9_invalid_inputs_and_reviewer_audit_trail(client, db_session, bad_id: str):
    """Invariant 9 (Property-based): Invalid inputs safely rejected; reviewer actions logged in audit trail."""
    resp = client.post(
        "/api/v1/calls",
        json={
            "call_id": bad_id,
            "agent_id": "agent-inv",
            "call_timestamp": datetime.now(UTC).isoformat(),
            "transcript": "Agent: Valid text",
        },
    )
    assert resp.status_code in {400, 422}


def test_invariant_9b_reviewer_actions_recorded_in_audit_trail(client, db_session):
    """Invariant 9: Every reviewer decision creates an immutable MANUAL_REVIEW_UPDATED audit event."""
    client.post(
        "/api/v1/calls",
        json={
            "call_id": "INV9-REV-001",
            "agent_id": "agent-inv",
            "call_timestamp": datetime.now(UTC).isoformat(),
            "transcript": (
                "Agent: Hello, this call is recorded and I am an AI virtual assistant.\n"
                "Agent: This offer is only valid for the next 15 minutes."
            ),
        },
    )
    rev = client.post(
        "/api/v1/calls/INV9-REV-001/review",
        json={"decision": "RESOLVED", "reviewer": "lead-auditor@yubi", "notes": "Verified context"},
    )
    assert rev.status_code == 200
    trail = client.get("/api/v1/calls/INV9-REV-001/audit-trail").json()
    assert any(
        e["stage"] == "MANUAL_REVIEW_UPDATED" and e["actor"] == "lead-auditor@yubi"
        for e in trail
    )


def test_invariant_10_distinguishes_confirmed_uncertain_and_org_isolation(client, db_session):
    """Invariant 10: Separates confirmed/uncertain/manual-review AND isolates tenants."""
    repo = CallRepository(db_session)
    repo.create_call_for_audit(
        CallIngestRequest(
            call_id="INV10-UNCERTAIN",
            agent_id="agent-inv",
            call_timestamp=datetime.now(UTC),
            transcript=(
                "Agent: Hello, this call is recorded and I am an AI virtual assistant.\n"
                "Agent: This offer is only valid for the next 15 minutes."
            ),
        )
    )
    audit = run_audit_pipeline(db_session, "INV10-UNCERTAIN")
    assert audit.audit_status == "MANUAL_REVIEW_REQUIRED"
    assert audit.requires_manual_review is True
    assert any(v.finding_status == "UNCERTAIN" for v in audit.violations)

    # Multi-org isolation: newly registered org cannot access default org's INV10-UNCERTAIN
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "org_name": "Isolated Tenant Corp",
            "email": "sec@isolated.test",
            "name": "Sec Admin",
            "password": "StrongPassword9!",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    r = client.get("/api/v1/calls/INV10-UNCERTAIN", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 404
