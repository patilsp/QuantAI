"""Phase 6 AI agent workforce: agent_runs, market_assessments, agent_approval_requests.

Revision ID: 0007_ai_agent_workforce_and_approvals
Revises: 0006_smart_alerts
Create Date: 2026-12-02 11:20:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_ai_agent_workforce_and_approvals"
down_revision: str | None = "0006_smart_alerts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agent_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_name", sa.String(length=48), nullable=False),
        sa.Column("trigger_type", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("model_id", sa.String(length=64), nullable=False),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column("input_snapshot_hash", sa.String(length=64), nullable=False),
        sa.Column("token_input", sa.Integer(), nullable=True),
        sa.Column("token_output", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed', 'timed_out', 'cancelled')",
            name=op.f("ck_agent_runs_status_valid"),
        ),
        sa.CheckConstraint(
            "trigger_type IN ('manual', 'scheduled', 'event')",
            name=op.f("ck_agent_runs_trigger_type_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_agent_runs_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_runs")),
    )
    op.create_index(op.f("ix_agent_runs_user_id"), "agent_runs", ["user_id"], unique=False)
    op.create_index(op.f("ix_agent_runs_agent_name"), "agent_runs", ["agent_name"], unique=False)
    op.create_index(op.f("ix_agent_runs_status"), "agent_runs", ["status"], unique=False)
    op.create_index(op.f("ix_agent_runs_started_at"), "agent_runs", ["started_at"], unique=False)

    op.create_table(
        "market_assessments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("instrument", sa.String(length=16), nullable=False),
        sa.Column("verdict", sa.String(length=24), nullable=False),
        sa.Column("confidence_band", sa.String(length=16), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("evidence_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("data_quality", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "verdict IN ('bullish', 'bearish', 'neutral', 'no_signal', 'insufficient_data')",
            name=op.f("ck_market_assessments_verdict_valid"),
        ),
        sa.CheckConstraint(
            "confidence_band IN ('low', 'medium', 'high', 'none')",
            name=op.f("ck_market_assessments_confidence_valid"),
        ),
        sa.CheckConstraint(
            "data_quality IN ('fresh', 'delayed', 'stale', 'unavailable')",
            name=op.f("ck_market_assessments_data_quality_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["agent_run_id"],
            ["agent_runs.id"],
            name=op.f("fk_market_assessments_agent_run_id_agent_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_market_assessments")),
    )
    op.create_index(
        op.f("ix_market_assessments_agent_run_id"),
        "market_assessments",
        ["agent_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_market_assessments_instrument"),
        "market_assessments",
        ["instrument"],
        unique=False,
    )
    op.create_index(
        op.f("ix_market_assessments_created_at"),
        "market_assessments",
        ["created_at"],
        unique=False,
    )

    op.create_table(
        "agent_approval_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("proposal_type", sa.String(length=32), nullable=False),
        sa.Column("payload_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending_review', 'approved_by_human', 'rejected_by_human', 'expired')",
            name=op.f("ck_agent_approval_requests_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["agent_run_id"],
            ["agent_runs.id"],
            name=op.f("fk_agent_approval_requests_agent_run_id_agent_runs"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["users.id"],
            name=op.f("fk_agent_approval_requests_reviewed_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_approval_requests")),
    )
    op.create_index(
        op.f("ix_agent_approval_requests_agent_run_id"),
        "agent_approval_requests",
        ["agent_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_approval_requests_status"),
        "agent_approval_requests",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_agent_approval_requests_status"), table_name="agent_approval_requests")
    op.drop_index(
        op.f("ix_agent_approval_requests_agent_run_id"), table_name="agent_approval_requests"
    )
    op.drop_table("agent_approval_requests")

    op.drop_index(op.f("ix_market_assessments_created_at"), table_name="market_assessments")
    op.drop_index(op.f("ix_market_assessments_instrument"), table_name="market_assessments")
    op.drop_index(op.f("ix_market_assessments_agent_run_id"), table_name="market_assessments")
    op.drop_table("market_assessments")

    op.drop_index(op.f("ix_agent_runs_started_at"), table_name="agent_runs")
    op.drop_index(op.f("ix_agent_runs_status"), table_name="agent_runs")
    op.drop_index(op.f("ix_agent_runs_agent_name"), table_name="agent_runs")
    op.drop_index(op.f("ix_agent_runs_user_id"), table_name="agent_runs")
    op.drop_table("agent_runs")
