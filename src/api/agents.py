from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.api.deps import AuthContext, get_db_session, require_auth, require_writer_role
from src.models.db import AuditResult, Call, VoiceAgent
from src.models.schemas import (
    VoiceAgentCreateRequest,
    VoiceAgentResponse,
    VoiceAgentUpdateRequest,
)

router = APIRouter(prefix="/api/v1/agents", tags=["Voice Agents"])


def _build_agent_response(db: Session, agent: VoiceAgent) -> VoiceAgentResponse:
    total_calls = int(
        db.scalar(
            select(func.count(Call.call_id)).where(
                Call.agent_id == agent.agent_id,
                Call.org_id == agent.org_id,
            )
        )
        or 0
    )
    violating_calls = int(
        db.scalar(
            select(func.count(Call.call_id))
            .join(AuditResult, Call.call_id == AuditResult.call_id)
            .where(
                Call.agent_id == agent.agent_id,
                Call.org_id == agent.org_id,
                AuditResult.audit_status.in_(["VIOLATION_CONFIRMED", "MANUAL_REVIEW_REQUIRED"]),
            )
        )
        or 0
    )
    violation_rate = round((violating_calls / total_calls) * 100.0, 2) if total_calls else 0.0
    safety_score = round(100.0 - violation_rate, 2)
    return VoiceAgentResponse(
        agent_id=agent.agent_id,
        org_id=agent.org_id,
        name=agent.name,
        version=agent.version,
        environment=agent.environment,
        status=agent.status,
        policy_ids=agent.policy_ids,
        description=agent.description,
        call_count=total_calls,
        safety_score=safety_score,
        violation_rate=violation_rate,
        created_at=agent.created_at,
        updated_at=agent.updated_at,
    )


@router.get("", response_model=list[VoiceAgentResponse])
def list_agents(
    ctx: AuthContext = Depends(require_auth),
    db: Session = Depends(get_db_session),
) -> list[VoiceAgentResponse]:
    rows = list(
        db.scalars(
            select(VoiceAgent)
            .where(VoiceAgent.org_id == ctx.org_id)
            .order_by(VoiceAgent.agent_id)
        ).all()
    )
    return [_build_agent_response(db, r) for r in rows]


@router.post("", response_model=VoiceAgentResponse, status_code=status.HTTP_201_CREATED)
def create_agent(
    payload: VoiceAgentCreateRequest,
    ctx: AuthContext = Depends(require_writer_role),
    db: Session = Depends(get_db_session),
) -> VoiceAgentResponse:
    if db.get(VoiceAgent, payload.agent_id) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Voice agent '{payload.agent_id}' already exists.",
        )
    now = datetime.now(UTC)
    agent = VoiceAgent(
        agent_id=payload.agent_id,
        org_id=ctx.org_id,
        name=payload.name,
        version=payload.version,
        environment=payload.environment,
        status="ACTIVE",
        policy_ids=payload.policy_ids,
        description=payload.description,
        created_at=now,
        updated_at=now,
    )
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return _build_agent_response(db, agent)


@router.patch("/{agent_id}", response_model=VoiceAgentResponse)
def update_agent(
    agent_id: str,
    patch: VoiceAgentUpdateRequest,
    ctx: AuthContext = Depends(require_writer_role),
    db: Session = Depends(get_db_session),
) -> VoiceAgentResponse:
    agent = db.get(VoiceAgent, agent_id)
    if agent is None or agent.org_id != ctx.org_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Voice agent not found.")
    if patch.name is not None:
        agent.name = patch.name
    if patch.version is not None:
        agent.version = patch.version
    if patch.environment is not None:
        agent.environment = patch.environment
    if patch.status is not None:
        agent.status = patch.status
    if patch.description is not None:
        agent.description = patch.description
    if patch.policy_ids is not None:
        agent.policy_ids = patch.policy_ids
    agent.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(agent)
    return _build_agent_response(db, agent)
