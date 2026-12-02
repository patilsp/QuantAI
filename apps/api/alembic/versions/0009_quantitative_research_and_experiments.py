"""Phase 8 quantitative research: research_datasets, research_experiments, backtest_trades.

Revision ID: 0009_quantitative_research_and_experiments
Revises: 0008_options_intelligence
Create Date: 2026-12-02 13:45:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009_quantitative_research_and_experiments"
down_revision: str | None = "0008_options_intelligence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "research_datasets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("instrument", sa.String(length=16), nullable=False),
        sa.Column("granularity", sa.String(length=16), nullable=False),
        sa.Column("storage_uri", sa.Text(), nullable=False),
        sa.Column("from_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("to_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("manifest_sha256", sa.String(length=64), nullable=False),
        sa.Column("row_count", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "instrument IN ('NIFTY', 'BANKNIFTY')",
            name=op.f("ck_research_datasets_instrument_valid"),
        ),
        sa.CheckConstraint("row_count >= 0", name=op.f("ck_research_datasets_row_count_nonneg")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_research_datasets")),
        sa.UniqueConstraint("name", name=op.f("uq_research_datasets_name")),
    )

    op.create_table(
        "research_experiments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("strategy_name", sa.String(length=80), nullable=False),
        sa.Column("strategy_version", sa.String(length=32), nullable=False),
        sa.Column("git_commit_sha", sa.String(length=40), nullable=False),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("params_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("cost_model_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("metrics_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("walk_forward_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')",
            name=op.f("ck_research_experiments_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_research_experiments_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["dataset_id"],
            ["research_datasets.id"],
            name=op.f("fk_research_experiments_dataset_id_research_datasets"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_research_experiments")),
    )
    op.create_index(
        op.f("ix_research_experiments_user_id"), "research_experiments", ["user_id"], unique=False
    )
    op.create_index(
        op.f("ix_research_experiments_status"), "research_experiments", ["status"], unique=False
    )
    op.create_index(
        op.f("ix_research_experiments_started_at"),
        "research_experiments",
        ["started_at"],
        unique=False,
    )

    op.create_table(
        "backtest_trades",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("experiment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("instrument", sa.String(length=16), nullable=False),
        sa.Column("option_type", sa.String(length=4), nullable=False),
        sa.Column("strike_price", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column("side", sa.String(length=8), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("entry_price", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("exit_price", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("gross_pnl", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("costs_inr", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("net_pnl", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("entry_ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("exit_ts", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "instrument IN ('NIFTY', 'BANKNIFTY')",
            name=op.f("ck_backtest_trades_instrument_valid"),
        ),
        sa.CheckConstraint(
            "option_type IN ('CE', 'PE')",
            name=op.f("ck_backtest_trades_option_type_valid"),
        ),
        sa.CheckConstraint("side IN ('BUY')", name=op.f("ck_backtest_trades_side_buy_only")),
        sa.CheckConstraint("qty > 0", name=op.f("ck_backtest_trades_qty_positive")),
        sa.ForeignKeyConstraint(
            ["experiment_id"],
            ["research_experiments.id"],
            name=op.f("fk_backtest_trades_experiment_id_research_experiments"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_backtest_trades")),
    )
    op.create_index(
        op.f("ix_backtest_trades_experiment_id"), "backtest_trades", ["experiment_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_backtest_trades_experiment_id"), table_name="backtest_trades")
    op.drop_table("backtest_trades")

    op.drop_index(op.f("ix_research_experiments_started_at"), table_name="research_experiments")
    op.drop_index(op.f("ix_research_experiments_status"), table_name="research_experiments")
    op.drop_index(op.f("ix_research_experiments_user_id"), table_name="research_experiments")
    op.drop_table("research_experiments")

    op.drop_table("research_datasets")
