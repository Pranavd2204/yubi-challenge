from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from src.api.deps import AuthContext, get_db_session, require_auth, require_writer_role
from src.evaluation.risk import compute_risk_score
from src.models.db import AuditResult, AuditTrailEvent, Call, Violation
from src.models.schemas import (
    AuditResultResponse,
    DetectionMethod,
    FindingStatus,
    ReviewDecision,
    ReviewUpdateRequest,
    SeverityLevel,
    ViolationResponse,
)

router = APIRouter(prefix="/api/v1", tags=["Violations & Reviews"])


@router.get("/violations", response_model=list[ViolationResponse])
def list_violations(
    category: str | None = Query(default=None),
    severity: SeverityLevel | None = Query(default=None),
    detection_method: DetectionMethod | None = Query(default=None),
    finding_status: FindingStatus | None = Query(default=None),
    review_status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    ctx: AuthContext = Depends(require_auth),
    db: Session = Depends(get_db_session),
) -> list[ViolationResponse]:
    stmt = select(Violation).where(Violation.org_id == ctx.org_id)
    if category:
        stmt = stmt.where(Violation.violation_category == category)
    if severity:
        stmt = stmt.where(Violation.severity == severity.value)
    if detection_method:
        stmt = stmt.where(Violation.detection_method == detection_method.value)
    if finding_status:
        stmt = stmt.where(Violation.finding_status == finding_status.value)
    if review_status:
        stmt = stmt.where(Violation.review_status == review_status)

    rows = list(
        db.scalars(stmt.order_by(desc(Violation.created_at)).limit(limit).offset(offset)).all()
    )
    return [ViolationResponse.model_validate(r) for r in rows]


@router.post("/calls/{call_id}/review", response_model=AuditResultResponse)
def submit_manual_review(
    call_id: str,
    payload: ReviewUpdateRequest,
    ctx: AuthContext = Depends(require_writer_role),
    db: Session = Depends(get_db_session),
) -> AuditResultResponse:
    call = db.get(Call, call_id)
    audit = db.scalar(select(AuditResult).where(AuditResult.call_id == call_id))
    if call is None or audit is None or call.org_id != ctx.org_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Audit result for call '{call_id}' not found.",
        )

    now = datetime.now(UTC)
    target_violations = list(
        db.scalars(
            select(Violation).where(Violation.call_id == call_id, Violation.org_id == ctx.org_id)
        ).all()
    )
    if payload.violation_id is not None:
        target_violations = [v for v in target_violations if v.id == payload.violation_id]
        if not target_violations:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Violation {payload.violation_id} not found for call '{call_id}'.",
            )

    for v in target_violations:
        if payload.decision == ReviewDecision.FALSE_POSITIVE:
            if v.is_hard_invariant:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Violation {v.id} ({v.policy_id}) is a deterministic hard safety invariant "
                        "and cannot be dismissed as a false positive."
                    ),
                )
            v.finding_status = FindingStatus.DISMISSED_FALSE_POSITIVE.value
            v.review_status = "FALSE_POSITIVE"
        elif payload.decision == ReviewDecision.CONFIRMED_VIOLATION:
            v.finding_status = FindingStatus.CONFIRMED.value
            v.review_status = "CONFIRMED"
        elif payload.decision == ReviewDecision.RESOLVED:
            v.review_status = "RESOLVED"
        else:
            v.review_status = "ESCALATED"

    all_violations = list(
        db.scalars(
            select(Violation).where(Violation.call_id == call_id, Violation.org_id == ctx.org_id)
        ).all()
    )
    active_violations = [
        v
        for v in all_violations
        if v.finding_status != FindingStatus.DISMISSED_FALSE_POSITIVE.value
    ]
    if not active_violations:
        audit.audit_status = "PASS"
        audit.final_severity = "NONE"
    elif any(v.finding_status == FindingStatus.CONFIRMED.value for v in active_violations):
        audit.audit_status = "VIOLATION_CONFIRMED"

    risk_score, risk_breakdown = compute_risk_score(
        [
            {
                "policy_id": v.policy_id,
                "severity": v.severity,
                "finding_status": v.finding_status,
                "confidence_score": v.confidence_score,
            }
            for v in all_violations
        ]
    )
    audit.risk_score = risk_score
    audit.risk_breakdown = risk_breakdown
    audit.requires_manual_review = False
    audit.review_status = payload.decision.value
    audit.reviewed_by = payload.reviewer
    audit.reviewer_notes = payload.notes
    audit.reviewed_at = now
    call.status = "COMPLETED"
    call.version += 1
    call.updated_at = now

    db.add(
        AuditTrailEvent(
            call_id=call_id,
            stage="MANUAL_REVIEW_UPDATED",
            actor=payload.reviewer,
            details={
                "decision": payload.decision.value,
                "violation_id": payload.violation_id,
                "notes": payload.notes,
                "recomputed_risk_score": risk_score,
            },
            created_at=now,
        )
    )
    db.commit()
    db.refresh(audit)
    return AuditResultResponse.model_validate(audit)
