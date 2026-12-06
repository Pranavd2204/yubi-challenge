"""VoiceGuard AI organizations, users, voice agents, and risk scoring

Revision ID: 0002_voiceguard_orgs_agents_risk
Revises: 0001_initial_schema
Create Date: 2026-12-05 00:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_voiceguard_orgs_agents_risk"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_VARIANT = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column("org_id", sa.String(length=64), primary_key=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_organizations_slug", "organizations", ["slug"])

    op.create_table(
        "users",
        sa.Column("user_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "org_id",
            sa.String(length=64),
            sa.ForeignKey("organizations.org_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("email", sa.String(length=256), nullable=False, unique=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("password_hash", sa.String(length=256), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_org_id", "users", ["org_id"])
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "voice_agents",
        sa.Column("agent_id", sa.String(length=128), primary_key=True),
        sa.Column("org_id", sa.String(length=64), nullable=False, server_default="org-yubi-demo"),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("environment", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("policy_ids", JSON_VARIANT, nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_voice_agents_org_id", "voice_agents", ["org_id"])
    op.create_index("ix_voice_agents_status", "voice_agents", ["status"])

    op.add_column(
        "calls",
        sa.Column("org_id", sa.String(length=64), nullable=False, server_default="org-yubi-demo"),
    )
    op.add_column(
        "calls",
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("calls", sa.Column("audio_url", sa.String(length=512), nullable=True))
    op.create_index("ix_calls_org_id", "calls", ["org_id"])
    op.create_index("ix_calls_org_created", "calls", ["org_id", "created_at"])

    op.add_column(
        "policies",
        sa.Column("org_id", sa.String(length=64), nullable=False, server_default="org-yubi-demo"),
    )
    op.add_column(
        "policies",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_policies_org_id", "policies", ["org_id"])

    op.add_column(
        "audit_results",
        sa.Column("org_id", sa.String(length=64), nullable=False, server_default="org-yubi-demo"),
    )
    op.add_column(
        "audit_results",
        sa.Column("risk_score", sa.Float(), nullable=False, server_default="0.0"),
    )
    op.add_column(
        "audit_results",
        sa.Column("risk_breakdown", JSON_VARIANT, nullable=False, server_default="{}"),
    )
    op.create_index("ix_audit_results_org_id", "audit_results", ["org_id"])
    op.create_index("ix_audit_results_risk_score", "audit_results", ["risk_score"])

    op.add_column(
        "violations",
        sa.Column("org_id", sa.String(length=64), nullable=False, server_default="org-yubi-demo"),
    )
    op.create_index("ix_violations_org_id", "violations", ["org_id"])


def downgrade() -> None:
    op.drop_index("ix_violations_org_id", "violations")
    op.drop_column("violations", "org_id")
    op.drop_index("ix_audit_results_risk_score", "audit_results")
    op.drop_index("ix_audit_results_org_id", "audit_results")
    op.drop_column("audit_results", "risk_breakdown")
    op.drop_column("audit_results", "risk_score")
    op.drop_column("audit_results", "org_id")
    op.drop_index("ix_policies_org_id", "policies")
    op.drop_column("policies", "created_at")
    op.drop_column("policies", "org_id")
    op.drop_index("ix_calls_org_created", "calls")
    op.drop_index("ix_calls_org_id", "calls")
    op.drop_column("calls", "audio_url")
    op.drop_column("calls", "is_simulated")
    op.drop_column("calls", "org_id")
    op.drop_table("voice_agents")
    op.drop_table("users")
    op.drop_table("organizations")
