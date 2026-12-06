import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from src.api.deps import AuthContext, get_db_session, require_auth, require_writer_role
from src.models.db import Policy, PolicyVersion
from src.models.schemas import (
    PolicyCreateRequest,
    PolicyResponse,
    PolicyTestRequest,
    PolicyUpdateRequest,
)
from src.persistence.repositories import PolicyRepository, normalize_transcript
from src.policy_engine.rules import RULE_DISPATCH

router = APIRouter(prefix="/api/v1/policies", tags=["Policies"])


@router.get("", response_model=list[PolicyResponse])
def list_policies(
    ctx: AuthContext = Depends(require_auth),
    db: Session = Depends(get_db_session),
) -> list[PolicyResponse]:
    rows = list(
        db.scalars(
            select(Policy)
            .where(Policy.org_id == ctx.org_id)
            .order_by(Policy.policy_id)
        ).all()
    )
    return [PolicyResponse.model_validate(r) for r in rows]


@router.post("", response_model=PolicyResponse, status_code=status.HTTP_201_CREATED)
def create_policy(
    payload: PolicyCreateRequest,
    ctx: AuthContext = Depends(require_writer_role),
    db: Session = Depends(get_db_session),
) -> PolicyResponse:
    if db.get(Policy, payload.policy_id) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Policy '{payload.policy_id}' already exists.",
        )

    for idx, pat in enumerate(payload.patterns):
        try:
            re.compile(pat)
        except re.error as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid regex pattern at index {idx}: {exc}",
            ) from exc

    rule_config = {
        "type": "regex_any",
        "patterns": [
            {"name": f"custom_rule_{i + 1}", "pattern": pat}
            for i, pat in enumerate(payload.patterns)
        ],
    }
    saved = PolicyRepository(db).upsert_policy(
        {
            "policy_id": payload.policy_id,
            "org_id": ctx.org_id,
            "name": payload.name,
            "description": payload.description,
            "category": payload.category,
            "severity": payload.severity.value,
            "detection_method": payload.detection_method.value,
            "enabled": payload.enabled,
            "version": payload.version,
            "is_hard_invariant": payload.is_hard_invariant,
            "escalation_threshold": payload.escalation_threshold,
            "speaker_scope": payload.speaker_scope,
            "rule_config": rule_config,
        },
        org_id=ctx.org_id,
    )
    return PolicyResponse.model_validate(saved)


@router.get("/{policy_id}/versions")
def list_policy_versions(
    policy_id: str,
    ctx: AuthContext = Depends(require_auth),
    db: Session = Depends(get_db_session),
) -> list[dict]:
    pol = db.get(Policy, policy_id)
    if pol is None or pol.org_id != ctx.org_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")
    versions = list(
        db.scalars(
            select(PolicyVersion)
            .where(PolicyVersion.policy_id == policy_id)
            .order_by(desc(PolicyVersion.created_at))
        ).all()
    )
    return [
        {
            "id": v.id,
            "policy_id": v.policy_id,
            "version": v.version,
            "definition_snapshot": v.definition_snapshot,
            "created_at": v.created_at,
        }
        for v in versions
    ]


@router.patch("/{policy_id}", response_model=PolicyResponse)
def update_policy(
    policy_id: str,
    patch: PolicyUpdateRequest,
    ctx: AuthContext = Depends(require_writer_role),
    db: Session = Depends(get_db_session),
) -> PolicyResponse:
    policy = db.get(Policy, policy_id)
    if policy is None or policy.org_id != ctx.org_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")

    next_version = patch.version
    if not next_version:
        parts = policy.version.split(".")
        if len(parts) == 3 and parts[2].isdigit():
            next_version = f"{parts[0]}.{parts[1]}.{int(parts[2]) + 1}"
        else:
            next_version = f"{policy.version}.1"

    updated_data = {
        "policy_id": policy.policy_id,
        "org_id": policy.org_id,
        "name": policy.name,
        "description": patch.description if patch.description is not None else policy.description,
        "category": policy.category,
        "severity": patch.severity.value if patch.severity is not None else policy.severity,
        "detection_method": policy.detection_method,
        "enabled": patch.enabled if patch.enabled is not None else policy.enabled,
        "version": next_version,
        "is_hard_invariant": policy.is_hard_invariant,
        "escalation_threshold": (
            patch.escalation_threshold
            if patch.escalation_threshold is not None
            else policy.escalation_threshold
        ),
        "speaker_scope": policy.speaker_scope,
        "rule_config": policy.rule_config,
    }
    saved = PolicyRepository(db).upsert_policy(updated_data, org_id=policy.org_id)
    return PolicyResponse.model_validate(saved)


@router.post("/{policy_id}/test")
def test_policy_against_transcript(
    policy_id: str,
    payload: PolicyTestRequest,
    ctx: AuthContext = Depends(require_auth),
    db: Session = Depends(get_db_session),
) -> dict:
    policy = db.get(Policy, policy_id)
    if policy is None or policy.org_id != ctx.org_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")
    turns, _ = normalize_transcript(payload.transcript)
    rule_type = policy.rule_config.get("type", "")
    evaluator = RULE_DISPATCH.get(rule_type)
    findings = evaluator(policy, turns) if evaluator else []
    return {
        "policy_id": policy.policy_id,
        "version": policy.version,
        "triggered": len(findings) > 0,
        "findings": [f.model_dump(mode="json") for f in findings],
    }
