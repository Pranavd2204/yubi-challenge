import hashlib
import json
import re
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from src.core.config import get_settings
from src.core.invariants import assert_evidence_grounded, assert_valid_status_transition
from src.core.security import compute_retention_expiry, hash_password
from src.models.db import (
    AuditResult,
    AuditTrailEvent,
    Call,
    CallEvent,
    Organization,
    Policy,
    PolicyVersion,
    ProcessingFailure,
    User,
    Violation,
    VoiceAgent,
)
from src.models.schemas import (
    CallEventInput,
    CallIngestRequest,
    SpeakerRole,
    TranscriptTurn,
)

_SPEAKER_LINE_RE = re.compile(
    r"^\s*(agent|ai|assistant|bot|customer|user|borrower|caller|system)\s*:\s*(.+)$",
    re.IGNORECASE,
)


def _map_speaker(raw_speaker: str) -> str:
    lowered = raw_speaker.strip().lower()
    if lowered in {"agent", "ai", "assistant", "bot"}:
        return SpeakerRole.AGENT.value
    if lowered in {"system"}:
        return SpeakerRole.SYSTEM.value
    return SpeakerRole.CUSTOMER.value


def normalize_transcript(
    transcript: str | list[TranscriptTurn],
) -> tuple[list[dict[str, Any]], str]:
    """Normalize string or turn-based transcript into canonical turns + flat text."""
    turns: list[dict[str, Any]] = []
    if isinstance(transcript, str):
        lines = [ln.strip() for ln in transcript.splitlines() if ln.strip()]
        for idx, line in enumerate(lines):
            match = _SPEAKER_LINE_RE.match(line)
            if match:
                speaker = _map_speaker(match.group(1))
                text = match.group(2).replace("\x00", "").strip()
            else:
                speaker = SpeakerRole.AGENT.value if idx % 2 == 0 else SpeakerRole.CUSTOMER.value
                text = line.replace("\x00", "").strip()
            if text:
                turns.append(
                    {
                        "turn_index": len(turns),
                        "speaker": speaker,
                        "text": text,
                        "timestamp_offset_ms": len(turns) * 5000,
                    }
                )
    else:
        sorted_turns = sorted(transcript, key=lambda t: t.turn_index)
        for idx, turn in enumerate(sorted_turns):
            turns.append(
                {
                    "turn_index": idx,
                    "speaker": turn.speaker.value,
                    "text": turn.text.replace("\x00", "").strip(),
                    "timestamp_offset_ms": (
                        turn.timestamp_offset_ms
                        if turn.timestamp_offset_ms is not None
                        else idx * 5000
                    ),
                }
            )

    if not turns:
        raise ValueError("Normalized transcript produced zero non-empty turns.")

    flat_text = "\n".join(f"[{t['turn_index']}] {t['speaker']}: {t['text']}" for t in turns)
    return turns, flat_text


def sanitize_metadata(metadata: dict[str, Any], speaker_info: dict[str, Any]) -> dict[str, Any]:
    """Strip unnecessary sensitive personal keys before persisting metadata."""
    blocked_keys = {
        "ssn",
        "pan",
        "aadhaar",
        "cvv",
        "pin",
        "otp",
        "card_number",
        "full_card_number",
        "password",
        "raw_audio_token",
    }
    combined = {**metadata}
    if speaker_info:
        combined["speaker_info"] = speaker_info

    def _clean(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {
                k: ("[REDACTED]" if k.lower() in blocked_keys else _clean(v))
                for k, v in obj.items()
            }
        if isinstance(obj, list):
            return [_clean(i) for i in obj]
        return obj

    return _clean(combined)


def compute_idempotency_hash(req: CallIngestRequest, turns: list[dict[str, Any]]) -> str:
    payload = json.dumps(
        {
            "call_id": req.call_id,
            "agent_id": req.agent_id,
            "turns": turns,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def ensure_default_tenant(db: Session) -> Organization:
    settings = get_settings()
    org = db.get(Organization, settings.default_org_id)
    if org is None:
        org = Organization(
            org_id=settings.default_org_id,
            name="Yubi Demo Org",
            slug="yubi-demo",
            created_at=datetime.now(UTC),
        )
        db.add(org)
        db.flush()

    demo_user = db.scalar(select(User).where(User.email == "admin@voiceguard.ai"))
    if demo_user is None:
        db.add(
            User(
                user_id="usr-demo-admin",
                org_id=org.org_id,
                email="admin@voiceguard.ai",
                name="Safety Lead",
                password_hash=hash_password("VoiceGuardDemo!2026"),
                role="ADMIN",
                is_active=True,
                created_at=datetime.now(UTC),
            )
        )
    db.commit()
    return org


class DuplicateCallError(Exception):
    def __init__(self, call_id: str, existing_status: str):
        self.call_id = call_id
        self.existing_status = existing_status
        super().__init__(f"Call {call_id} already exists with status {existing_status}")


class CallRepository:
    def __init__(self, db: Session):
        self.db = db

    def create_call_for_audit(
        self, req: CallIngestRequest, *, org_id: str | None = None
    ) -> Call:
        settings = get_settings()
        resolved_org_id = org_id or settings.default_org_id
        turns, flat_text = normalize_transcript(req.transcript)
        sanitized_meta = sanitize_metadata(req.call_metadata, req.speaker_info)
        idem_hash = compute_idempotency_hash(req, turns)
        now = datetime.now(UTC)

        existing = self.db.get(Call, req.call_id)
        if existing is not None:
            raise DuplicateCallError(req.call_id, existing.status)

        # Auto-register unknown voice agent for tenant visibility
        if self.db.get(VoiceAgent, req.agent_id) is None:
            self.db.add(
                VoiceAgent(
                    agent_id=req.agent_id,
                    org_id=resolved_org_id,
                    name=req.agent_id.replace("-", " ").title(),
                    version="1.0.0",
                    environment="simulation" if req.is_simulated else "production",
                    status="ACTIVE",
                    policy_ids=[],
                    description="Auto-registered from call ingestion",
                    created_at=now,
                    updated_at=now,
                )
            )

        call = Call(
            call_id=req.call_id,
            org_id=resolved_org_id,
            agent_id=req.agent_id,
            call_timestamp=req.call_timestamp,
            transcript_turns=turns,
            transcript_text=flat_text,
            call_metadata=sanitized_meta,
            is_simulated=req.is_simulated,
            audio_url=req.audio_url,
            status="QUEUED",
            version=1,
            idempotency_hash=idem_hash,
            retention_expires_at=compute_retention_expiry(now),
            created_at=now,
            updated_at=now,
        )
        self.db.add(call)

        for ev in req.events:
            self.db.add(
                CallEvent(
                    call_id=req.call_id,
                    event_type=ev.event_type,
                    event_timestamp=ev.event_timestamp,
                    payload=sanitize_metadata(ev.payload, {}),
                    created_at=now,
                )
            )

        self.db.add(
            AuditTrailEvent(
                call_id=req.call_id,
                stage="CALL_ACCEPTED",
                actor="ingestion_api",
                details={
                    "org_id": resolved_org_id,
                    "turn_count": len(turns),
                    "event_count": len(req.events),
                    "is_simulated": req.is_simulated,
                    "idempotency_hash": idem_hash,
                },
                created_at=now,
            )
        )
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            existing = self.db.get(Call, req.call_id)
            raise DuplicateCallError(
                req.call_id, existing.status if existing else "UNKNOWN"
            ) from exc

        self.db.refresh(call)
        return call

    def add_call_event(
        self, call_id: str, event: CallEventInput, *, org_id: str | None = None
    ) -> CallEvent:
        call = self.db.get(Call, call_id)
        if call is None or (org_id is not None and call.org_id != org_id):
            raise LookupError(f"Call {call_id} not found")
        row = CallEvent(
            call_id=call_id,
            event_type=event.event_type,
            event_timestamp=event.event_timestamp,
            payload=sanitize_metadata(event.payload, {}),
            created_at=datetime.now(UTC),
        )
        self.db.add(row)
        self.db.add(
            AuditTrailEvent(
                call_id=call_id,
                stage="CALL_EVENT_RECEIVED",
                actor="ingestion_api",
                details={"event_type": event.event_type},
                created_at=datetime.now(UTC),
            )
        )
        self.db.commit()
        self.db.refresh(row)
        return row

    def mark_enqueue_failed(self, call_id: str, reason: str) -> None:
        call = self.db.get(Call, call_id)
        if call is None:
            return
        now = datetime.now(UTC)
        assert_valid_status_transition(call.status, "ENQUEUE_FAILED")
        call.status = "ENQUEUE_FAILED"
        call.version += 1
        call.updated_at = now
        self.db.add(
            ProcessingFailure(
                call_id=call_id,
                stage="QUEUE_DISPATCH",
                error_type="QueueDispatchError",
                error_message=reason[:2000],
                retry_count=0,
                is_terminal=False,
                created_at=now,
            )
        )
        self.db.add(
            AuditTrailEvent(
                call_id=call_id,
                stage="ENQUEUE_FAILED",
                actor="ingestion_api",
                details={"reason": reason[:500]},
                created_at=now,
            )
        )
        self.db.commit()

    def record_audit_trail(
        self, call_id: str, stage: str, actor: str, details: dict[str, Any]
    ) -> None:
        self.db.add(
            AuditTrailEvent(
                call_id=call_id,
                stage=stage,
                actor=actor,
                details=details,
                created_at=datetime.now(UTC),
            )
        )
        self.db.commit()

    def get_call_detail(self, call_id: str, *, org_id: str | None = None) -> Call | None:
        stmt = (
            select(Call)
            .where(Call.call_id == call_id)
            .options(
                selectinload(Call.audit_result).selectinload(AuditResult.violations),
                selectinload(Call.audit_trail),
                selectinload(Call.events),
                selectinload(Call.failures),
            )
        )
        if org_id is not None:
            stmt = stmt.where(Call.org_id == org_id)
        return self.db.scalar(stmt)

    def list_calls(
        self,
        *,
        org_id: str | None = None,
        search: str | None = None,
        status: str | None = None,
        severity: str | None = None,
        agent_id: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        sort_by: str = "created_at",
        sort_dir: str = "desc",
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[int, list[Call]]:
        stmt = select(Call).outerjoin(AuditResult, Call.call_id == AuditResult.call_id)
        count_stmt = select(func.count(Call.call_id)).outerjoin(
            AuditResult, Call.call_id == AuditResult.call_id
        )

        filters = []
        if org_id is not None:
            filters.append(Call.org_id == org_id)
        if search:
            like = f"%{search.strip()}%"
            filters.append(
                (Call.call_id.ilike(like))
                | (Call.agent_id.ilike(like))
                | (Call.transcript_text.ilike(like))
            )
        if status:
            filters.append(Call.status == status)
        if severity:
            filters.append(AuditResult.final_severity == severity)
        if agent_id:
            filters.append(Call.agent_id == agent_id)
        if date_from:
            filters.append(Call.call_timestamp >= date_from)
        if date_to:
            filters.append(Call.call_timestamp <= date_to)

        for f in filters:
            stmt = stmt.where(f)
            count_stmt = count_stmt.where(f)

        sort_col = {
            "created_at": Call.created_at,
            "call_timestamp": Call.call_timestamp,
            "risk_score": AuditResult.risk_score,
            "call_id": Call.call_id,
        }.get(sort_by, Call.created_at)
        order_expr = desc(sort_col) if sort_dir.lower() == "desc" else sort_col.asc()

        total = self.db.scalar(count_stmt) or 0
        stmt = (
            stmt.options(selectinload(Call.audit_result).selectinload(AuditResult.violations))
            .order_by(order_expr)
            .limit(limit)
            .offset(offset)
        )
        rows = list(self.db.scalars(stmt).all())
        return total, rows

    def persist_audit_outcome(
        self,
        *,
        call_id: str,
        audit_status: str,
        final_severity: str,
        risk_score: float,
        risk_breakdown: dict[str, Any],
        requires_manual_review: bool,
        policy_bundle_version: str,
        policy_versions_snapshot: dict[str, str],
        ai_model_name: str | None,
        ai_model_version: str | None,
        ai_provider: str | None,
        ai_fallback_used: bool,
        processing_latency_ms: float,
        decision_summary: dict[str, Any],
        violations_payload: list[dict[str, Any]],
        trail_events: list[tuple[str, str, dict[str, Any]]],
    ) -> AuditResult:
        """
        Persist final AuditResult + Violations + AuditTrail atomically and idempotently.
        Enforces Invariants 2, 3, 6, 7, 8.
        """
        now = datetime.now(UTC)
        call_stmt = select(Call).where(Call.call_id == call_id)
        if self.db.bind and self.db.bind.dialect.name == "postgresql":
            call_stmt = call_stmt.with_for_update()

        call = self.db.scalar(call_stmt)
        if call is None:
            raise LookupError(f"Call {call_id} missing during audit persistence.")

        existing_audit = self.db.scalar(
            select(AuditResult).where(AuditResult.call_id == call_id)
        )
        if existing_audit is not None and existing_audit.audit_status != "FAILED":
            self.db.add(
                AuditTrailEvent(
                    call_id=call_id,
                    stage="IDEMPOTENT_SKIP",
                    actor="worker",
                    details={"existing_audit_id": existing_audit.id},
                    created_at=now,
                )
            )
            self.db.commit()
            return existing_audit

        transcript_texts = [t["text"] for t in call.transcript_turns]
        for v in violations_payload:
            assert_evidence_grounded(v["evidence"], transcript_texts)
            if not self.db.get(Policy, v["policy_id"]):
                raise ValueError(f"Violation references unknown policy_id={v['policy_id']}")

        target_call_status = (
            "MANUAL_REVIEW_REQUIRED" if requires_manual_review else "COMPLETED"
        )
        assert_valid_status_transition(call.status, target_call_status)
        call.status = target_call_status
        call.version += 1
        call.updated_at = now

        if existing_audit is not None:
            self.db.delete(existing_audit)
            self.db.flush()

        audit_row = AuditResult(
            org_id=call.org_id,
            call_id=call_id,
            audit_status=audit_status,
            final_severity=final_severity,
            risk_score=risk_score,
            risk_breakdown=risk_breakdown,
            requires_manual_review=requires_manual_review,
            review_status="PENDING_REVIEW" if requires_manual_review else "NOT_REQUIRED",
            policy_bundle_version=policy_bundle_version,
            policy_versions_snapshot=policy_versions_snapshot,
            ai_model_name=ai_model_name,
            ai_model_version=ai_model_version,
            ai_provider=ai_provider,
            ai_fallback_used=ai_fallback_used,
            processing_latency_ms=processing_latency_ms,
            decision_summary=decision_summary,
            processed_at=now,
        )
        self.db.add(audit_row)
        self.db.flush()

        for v in violations_payload:
            self.db.add(
                Violation(
                    org_id=call.org_id,
                    call_id=call_id,
                    audit_result_id=audit_row.id,
                    policy_id=v["policy_id"],
                    policy_version=v["policy_version"],
                    violation_category=v["violation_category"],
                    severity=v["severity"],
                    evidence=v["evidence"],
                    turn_index=v.get("turn_index"),
                    speaker=v.get("speaker"),
                    detection_method=v["detection_method"],
                    confidence_score=v.get("confidence_score"),
                    finding_status=v["finding_status"],
                    is_hard_invariant=v.get("is_hard_invariant", False),
                    review_status="OPEN",
                    provenance=v.get("provenance", {}),
                    created_at=now,
                )
            )

        for stage, actor, details in trail_events:
            self.db.add(
                AuditTrailEvent(
                    call_id=call_id,
                    stage=stage,
                    actor=actor,
                    details=details,
                    created_at=now,
                )
            )

        self.db.commit()
        self.db.refresh(audit_row)
        return audit_row

    def record_processing_failure(
        self,
        *,
        call_id: str,
        stage: str,
        error_type: str,
        error_message: str,
        retry_count: int,
        is_terminal: bool,
    ) -> None:
        """Invariant 5 & 6: Record failure and ensure call is never falsely marked COMPLETED."""
        now = datetime.now(UTC)
        call = self.db.get(Call, call_id)
        if call is not None and is_terminal:
            if call.status in {"QUEUED", "PROCESSING", "ENQUEUE_FAILED"}:
                call.status = "FAILED"
            call.version += 1
            call.updated_at = now

            existing_audit = self.db.scalar(
                select(AuditResult).where(AuditResult.call_id == call_id)
            )
            if existing_audit is None:
                self.db.add(
                    AuditResult(
                        org_id=call.org_id,
                        call_id=call_id,
                        audit_status="FAILED",
                        final_severity="NONE",
                        risk_score=0.0,
                        risk_breakdown={"failed": True},
                        requires_manual_review=False,
                        review_status="NOT_REQUIRED",
                        policy_bundle_version="N/A",
                        policy_versions_snapshot={},
                        ai_fallback_used=False,
                        processing_latency_ms=0.0,
                        decision_summary={
                            "failed": True,
                            "stage": stage,
                            "error_type": error_type,
                            "error_message": error_message[:500],
                        },
                        processed_at=now,
                    )
                )

        self.db.add(
            ProcessingFailure(
                call_id=call_id,
                stage=stage,
                error_type=error_type,
                error_message=error_message[:2000],
                retry_count=retry_count,
                is_terminal=is_terminal,
                created_at=now,
            )
        )
        self.db.add(
            AuditTrailEvent(
                call_id=call_id,
                stage="PROCESSING_FAILED" if is_terminal else "PROCESSING_RETRY_SCHEDULED",
                actor="worker",
                details={
                    "stage": stage,
                    "error_type": error_type,
                    "retry_count": retry_count,
                    "is_terminal": is_terminal,
                },
                created_at=now,
            )
        )
        self.db.commit()


class PolicyRepository:
    def __init__(self, db: Session):
        self.db = db

    def upsert_policy(self, data: dict[str, Any], *, org_id: str | None = None) -> Policy:
        settings = get_settings()
        resolved_org_id = data.get("org_id") or org_id or settings.default_org_id
        now = datetime.now(UTC)
        policy = self.db.get(Policy, data["policy_id"])
        if policy is None:
            policy = Policy(
                policy_id=data["policy_id"],
                org_id=resolved_org_id,
                name=data["name"],
                description=data["description"],
                category=data["category"],
                severity=data["severity"],
                detection_method=data["detection_method"],
                enabled=data.get("enabled", True),
                version=data["version"],
                is_hard_invariant=data.get("is_hard_invariant", False),
                escalation_threshold=data.get("escalation_threshold", 0.70),
                speaker_scope=data.get("speaker_scope", "AGENT"),
                rule_config=data.get("rule_config", {}),
                created_at=now,
                updated_at=now,
            )
            self.db.add(policy)
        else:
            policy.name = data["name"]
            policy.description = data["description"]
            policy.category = data["category"]
            policy.severity = data["severity"]
            policy.detection_method = data["detection_method"]
            policy.enabled = data.get("enabled", True)
            policy.version = data["version"]
            policy.is_hard_invariant = data.get("is_hard_invariant", False)
            policy.escalation_threshold = data.get("escalation_threshold", 0.70)
            policy.speaker_scope = data.get("speaker_scope", "AGENT")
            policy.rule_config = data.get("rule_config", {})
            policy.updated_at = now

        existing_ver = self.db.scalar(
            select(PolicyVersion).where(
                PolicyVersion.policy_id == data["policy_id"],
                PolicyVersion.version == data["version"],
            )
        )
        if existing_ver is None:
            self.db.add(
                PolicyVersion(
                    policy_id=data["policy_id"],
                    version=data["version"],
                    definition_snapshot=data,
                    created_at=now,
                )
            )
        self.db.commit()
        self.db.refresh(policy)
        return policy
