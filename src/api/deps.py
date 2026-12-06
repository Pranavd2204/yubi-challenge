from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from src.core.config import get_settings
from src.core.security import decode_access_token, verify_api_key
from src.persistence.database import get_db


@dataclass(frozen=True)
class AuthContext:
    user_id: str
    org_id: str
    role: str
    email: str
    name: str
    is_authenticated: bool


def get_db_session(db: Session = Depends(get_db)) -> Session:
    return db


def require_auth(
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> AuthContext:
    settings = get_settings()
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        claims = decode_access_token(token)
        return AuthContext(
            user_id=str(claims["sub"]),
            org_id=str(claims["org_id"]),
            role=str(claims.get("role", "AUDITOR")),
            email=str(claims.get("email", "")),
            name=str(claims.get("name", "User")),
            is_authenticated=True,
        )

    verify_api_key(x_api_key)
    return AuthContext(
        user_id="usr-demo-admin",
        org_id=settings.default_org_id,
        role="ADMIN",
        email="admin@voiceguard.ai",
        name="Safety Lead",
        is_authenticated=False,
    )


def require_writer_role(ctx: AuthContext = Depends(require_auth)) -> AuthContext:
    if ctx.role not in {"ADMIN", "AUDITOR"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Role 'VIEWER' does not have permission to modify resources.",
        )
    return ctx
