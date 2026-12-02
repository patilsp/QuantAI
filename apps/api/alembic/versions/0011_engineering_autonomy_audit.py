"""Phase 10 engineering autonomy: engineering_tasks audit table.

Revision ID: 0011_engineering_autonomy_audit
Revises: 0010_risk_guardian_paper_trading_and_journal
Create Date: 2026-12-02 14:30:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0011_engineering_autonomy_audit"
down_revision: str | None = "0010_risk_guardian_paper_trading_and_journal"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "engineering_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("github_issue_url", sa.Text(), nullable=True),
        sa.Column("github_pr_url", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column(
            "verification_output_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("approved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "task_type IN ('ci_diagnosis', 'dep_update', 'doc_drift', 'issue_triage', 'release_prep')",
            name=op.f("ck_engineering_tasks_type_valid"),
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'awaiting_approval', 'approved', 'rejected', 'completed', 'failed')",
            name=op.f("ck_engineering_tasks_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"],
            ["users.id"],
            name=op.f("fk_engineering_tasks_approved_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_engineering_tasks")),
    )
    op.create_index(
        op.f("ix_engineering_tasks_status"), "engineering_tasks", ["status"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_engineering_tasks_status"), table_name="engineering_tasks")
    op.drop_table("engineering_tasks")
