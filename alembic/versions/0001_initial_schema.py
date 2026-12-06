"""Initial schema for AI Voice Agent Safety & Invariant Verification

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-04 00:00:00
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_VARIANT = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "calls",
        sa.Column("call_id", sa.String(length=128), primary_key=True),
        sa.Column("agent_id", sa.String(length=128), nullable=False),
        sa.Column("call_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("transcript_turns", JSON_VARIANT, nullable=False),
        sa.Column("transcript_text", sa.Text(), nullable=False),
        sa.Column("call_metadata", JSON_VARIANT, nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("idempotency_hash", sa.String(length=64), nullable=False),
        sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_calls_agent_id", "calls", ["agent_id"])
    op.create_index("ix_calls_call_timestamp", "calls", ["call_timestamp"])
    op.create_index("ix_calls_status", "calls", ["status"])
    op.create_index("ix_calls_created_at", "calls", ["created_at"])
    op.create_index("ix_calls_retention_expires_at", "calls", ["retention_expires_at"])
    op.create_index("ix_calls_status_created", "calls", ["status", "created_at"])
    op.create_index("ix_calls_agent_timestamp", "calls", ["agent_id", "call_timestamp"])

    op.create_table(
        "policies",
        sa.Column("policy_id", sa.String(length=64), primary_key=True),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("detection_method", sa.String(length=32), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("is_hard_invariant", sa.Boolean(), nullable=False),
        sa.Column("escalation_threshold", sa.Float(), nullable=False),
        sa.Column("speaker_scope", sa.String(length=16), nullable=False),
        sa.Column("rule_config", JSON_VARIANT, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_policies_category", "policies", ["category"])

    op.create_table(
        "policy_versions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "policy_id",
            sa.String(length=64),
            sa.ForeignKey("policies.policy_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("definition_snapshot", JSON_VARIANT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("policy_id", "version", name="uq_policy_versions_policy_version"),
    )
    op.create_index("ix_policy_versions_policy_id", "policy_versions", ["policy_id"])

    op.create_table(
        "call_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "call_id",
            sa.String(length=128),
            sa.ForeignKey("calls.call_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("event_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", JSON_VARIANT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_call_events_call_id", "call_events", ["call_id"])

    op.create_table(
        "audit_results",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "call_id",
            sa.String(length=128),
            sa.ForeignKey("calls.call_id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("audit_status", sa.String(length=32), nullable=False),
        sa.Column("final_severity", sa.String(length=16), nullable=False),
        sa.Column("requires_manual_review", sa.Boolean(), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.String(length=128), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("policy_bundle_version", sa.String(length=64), nullable=False),
        sa.Column("policy_versions_snapshot", JSON_VARIANT, nullable=False),
        sa.Column("ai_model_name", sa.String(length=128), nullable=True),
        sa.Column("ai_model_version", sa.String(length=64), nullable=True),
        sa.Column("ai_provider", sa.String(length=64), nullable=True),
        sa.Column("ai_fallback_used", sa.Boolean(), nullable=False),
        sa.Column("processing_latency_ms", sa.Float(), nullable=False),
        sa.Column("decision_summary", JSON_VARIANT, nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_results_call_id", "audit_results", ["call_id"])
    op.create_index("ix_audit_results_audit_status", "audit_results", ["audit_status"])
    op.create_index("ix_audit_results_final_severity", "audit_results", ["final_severity"])
    op.create_index(
        "ix_audit_results_requires_manual_review", "audit_results", ["requires_manual_review"]
    )
    op.create_index("ix_audit_results_review_status", "audit_results", ["review_status"])
    op.create_index("ix_audit_results_processed_at", "audit_results", ["processed_at"])

    op.create_table(
        "violations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "call_id",
            sa.String(length=128),
            sa.ForeignKey("calls.call_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "audit_result_id",
            sa.Integer(),
            sa.ForeignKey("audit_results.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "policy_id",
            sa.String(length=64),
            sa.ForeignKey("policies.policy_id"),
            nullable=False,
        ),
        sa.Column("policy_version", sa.String(length=32), nullable=False),
        sa.Column("violation_category", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False),
        sa.Column("turn_index", sa.Integer(), nullable=True),
        sa.Column("speaker", sa.String(length=32), nullable=True),
        sa.Column("detection_method", sa.String(length=32), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("finding_status", sa.String(length=32), nullable=False),
        sa.Column("is_hard_invariant", sa.Boolean(), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("provenance", JSON_VARIANT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(evidence)) > 0", name="ck_violations_nonempty_evidence"),
    )
    op.create_index("ix_violations_call_id", "violations", ["call_id"])
    op.create_index("ix_violations_audit_result_id", "violations", ["audit_result_id"])
    op.create_index("ix_violations_policy_id", "violations", ["policy_id"])
    op.create_index("ix_violations_category", "violations", ["violation_category"])
    op.create_index("ix_violations_severity", "violations", ["severity"])
    op.create_index("ix_violations_detection_method", "violations", ["detection_method"])
    op.create_index("ix_violations_finding_status", "violations", ["finding_status"])
    op.create_index("ix_violations_review_status", "violations", ["review_status"])
    op.create_index("ix_violations_created_at", "violations", ["created_at"])
    op.create_index("ix_violations_severity_status", "violations", ["severity", "finding_status"])

    op.create_table(
        "audit_trail_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "call_id",
            sa.String(length=128),
            sa.ForeignKey("calls.call_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("stage", sa.String(length=64), nullable=False),
        sa.Column("actor", sa.String(length=64), nullable=False),
        sa.Column("details", JSON_VARIANT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_trail_events_call_id", "audit_trail_events", ["call_id"])
    op.create_index("ix_audit_trail_events_created_at", "audit_trail_events", ["created_at"])

    op.create_table(
        "processing_failures",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "call_id",
            sa.String(length=128),
            sa.ForeignKey("calls.call_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("stage", sa.String(length=64), nullable=False),
        sa.Column("error_type", sa.String(length=128), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("is_terminal", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_processing_failures_call_id", "processing_failures", ["call_id"])
    op.create_index("ix_processing_failures_created_at", "processing_failures", ["created_at"])


def downgrade() -> None:
    op.drop_table("processing_failures")
    op.drop_table("audit_trail_events")
    op.drop_table("violations")
    op.drop_table("audit_results")
    op.drop_table("call_events")
    op.drop_table("policy_versions")
    op.drop_table("policies")
    op.drop_table("calls")
