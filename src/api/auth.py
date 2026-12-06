import re
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.api.deps import AuthContext, get_db_session, require_auth
from src.core.security import create_access_token, hash_password, verify_password
from src.models.db import Organization, User
from src.models.schemas import (
    AuthTokenResponse,
    LoginRequest,
    RegisterRequest,
    UserProfileResponse,
    UserRole,
)
from src.persistence.repositories import PolicyRepository
from src.policy_engine.loader import load_policies_yaml

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:48] or f"org-{uuid.uuid4().hex[:6]}"


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest, db: Session = Depends(get_db_session)
) -> AuthTokenResponse:
    existing = db.scalar(select(User).where(User.email == payload.email.lower().strip()))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = datetime.now(UTC)
    org_id = f"org-{uuid.uuid4().hex[:10]}"
    slug = f"{_slugify(payload.org_name)}-{uuid.uuid4().hex[:4]}"
    org = Organization(
        org_id=org_id,
        name=payload.org_name.strip(),
        slug=slug,
        created_at=now,
    )
    db.add(org)
    db.flush()

    user_id = f"usr-{uuid.uuid4().hex[:10]}"
    user = User(
        user_id=user_id,
        org_id=org_id,
        email=payload.email.lower().strip(),
        name=payload.name.strip(),
        password_hash=hash_password(payload.password),
        role=UserRole.ADMIN.value,
        is_active=True,
        created_at=now,
    )
    db.add(user)
    db.commit()

    # Seed tenant-isolated starter policies so newly registered orgs can audit immediately
    try:
        _, starter_policies = load_policies_yaml()
        pol_repo = PolicyRepository(db)
        for pol in starter_policies:
            scoped_pol = {
                **pol,
                "policy_id": f"{pol['policy_id']}-{org_id[-4:].upper()}",
                "org_id": org_id,
            }
            pol_repo.upsert_policy(scoped_pol, org_id=org_id)
    except FileNotFoundError:
        pass

    token = create_access_token(
        user_id=user.user_id,
        org_id=org.org_id,
        role=user.role,
        email=user.email,
        name=user.name,
    )
    return AuthTokenResponse(
        access_token=token,
        user=UserProfileResponse(
            user_id=user.user_id,
            org_id=org.org_id,
            org_name=org.name,
            email=user.email,
            name=user.name,
            role=UserRole(user.role),
        ),
    )


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db_session)) -> AuthTokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower().strip()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled.",
        )

    org = db.get(Organization, user.org_id)
    org_name = org.name if org else user.org_id
    token = create_access_token(
        user_id=user.user_id,
        org_id=user.org_id,
        role=user.role,
        email=user.email,
        name=user.name,
    )
    return AuthTokenResponse(
        access_token=token,
        user=UserProfileResponse(
            user_id=user.user_id,
            org_id=user.org_id,
            org_name=org_name,
            email=user.email,
            name=user.name,
            role=UserRole(user.role),
        ),
    )


@router.post("/logout")
def logout() -> dict:
    return {"status": "logged_out"}


@router.get("/me", response_model=UserProfileResponse)
def get_me(
    ctx: AuthContext = Depends(require_auth),
    db: Session = Depends(get_db_session),
) -> UserProfileResponse:
    org = db.get(Organization, ctx.org_id)
    return UserProfileResponse(
        user_id=ctx.user_id,
        org_id=ctx.org_id,
        org_name=org.name if org else ctx.org_id,
        email=ctx.email,
        name=ctx.name,
        role=UserRole(ctx.role),
    )
