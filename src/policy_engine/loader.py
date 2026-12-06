from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.core.config import get_settings
from src.models.db import Policy
from src.persistence.repositories import PolicyRepository, ensure_default_tenant


def load_policies_yaml(config_path: str | None = None) -> tuple[str, list[dict[str, Any]]]:
    settings = get_settings()
    path = Path(config_path or settings.policies_config_path)
    if not path.exists():
        raise FileNotFoundError(f"Policies config file not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    bundle_version = str(data.get("bundle_version", "1.0.0"))
    policies = list(data.get("policies", []))
    return bundle_version, policies


def sync_policies_to_db(db: Session, config_path: str | None = None) -> str:
    ensure_default_tenant(db)
    bundle_version, policies = load_policies_yaml(config_path)
    repo = PolicyRepository(db)
    for pol in policies:
        repo.upsert_policy(pol)
    return bundle_version


def get_active_policies(db: Session, *, org_id: str | None = None) -> list[Policy]:
    stmt = select(Policy).where(Policy.enabled.is_(True))
    if org_id is not None:
        stmt = stmt.where(Policy.org_id == org_id)
    return list(db.scalars(stmt).all())
