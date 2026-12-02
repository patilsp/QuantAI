"""Phase 9: risk_profiles, risk_gate_evaluations, paper_orders, paper_positions, trade_journal_entries.

Revision ID: 0010_risk_guardian_paper_trading_and_journal
Revises: 0009_quantitative_research_and_experiments
Create Date: 2026-12-02 14:10:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010_risk_guardian_paper_trading_and_journal"
down_revision: str | None = "0009_quantitative_research_and_experiments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "risk_profiles",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "allocated_capital_inr",
            sa.Numeric(precision=18, scale=2),
            nullable=False,
            server_default=sa.text("100000.00"),
        ),
        sa.Column(
            "max_daily_loss_inr",
            sa.Numeric(precision=18, scale=2),
            nullable=False,
            server_default=sa.text("3000.00"),
        ),
        sa.Column(
            "max_risk_per_trade_inr",
            sa.Numeric(precision=18, scale=2),
            nullable=False,
            server_default=sa.text("1500.00"),
        ),
        sa.Column(
            "max_deployment_pct",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
            server_default=sa.text("30.00"),
        ),
        sa.Column("max_trades_per_day", sa.Integer(), nullable=False, server_default=sa.text("5")),
        sa.Column(
            "max_concurrent_positions", sa.Integer(), nullable=False, server_default=sa.text("2")
        ),
        sa.Column(
            "max_consecutive_losses", sa.Integer(), nullable=False, server_default=sa.text("3")
        ),
        sa.Column("manual_halt", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "allocated_capital_inr > 0",
            name=op.f("ck_risk_profiles_capital_positive"),
        ),
        sa.CheckConstraint(
            "max_trades_per_day > 0",
            name=op.f("ck_risk_profiles_max_trades_positive"),
        ),
        sa.CheckConstraint(
            "max_concurrent_positions > 0",
            name=op.f("ck_risk_profiles_max_concurrent_positive"),
        ),
        sa.CheckConstraint(
            "max_consecutive_losses > 0",
            name=op.f("ck_risk_profiles_max_consec_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_risk_profiles_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_risk_profiles")),
    )

    op.create_table(
        "risk_gate_evaluations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("decision", sa.String(length=16), nullable=False),
        sa.Column("reasons_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("input_snapshot_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "decision IN ('allowed', 'blocked')",
            name=op.f("ck_risk_gate_evaluations_decision_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_risk_gate_evaluations_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_risk_gate_evaluations")),
    )
    op.create_index(
        op.f("ix_risk_gate_evaluations_user_id"),
        "risk_gate_evaluations",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "paper_orders",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("risk_eval_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("instrument", sa.String(length=16), nullable=False),
        sa.Column("option_type", sa.String(length=4), nullable=False),
        sa.Column("strike_price", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column("side", sa.String(length=8), nullable=False),
        sa.Column("product_type", sa.String(length=16), nullable=False),
        sa.Column("order_action", sa.String(length=16), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("fill_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("costs_inr", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("idempotency_key", sa.String(length=96), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("filled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "instrument IN ('NIFTY', 'BANKNIFTY')",
            name=op.f("ck_paper_orders_instrument_valid"),
        ),
        sa.CheckConstraint(
            "option_type IN ('CE', 'PE')",
            name=op.f("ck_paper_orders_option_type_valid"),
        ),
        sa.CheckConstraint("side IN ('BUY')", name=op.f("ck_paper_orders_side_buy_only")),
        sa.CheckConstraint(
            "product_type IN ('INTRADAY')",
            name=op.f("ck_paper_orders_product_intraday_only"),
        ),
        sa.CheckConstraint(
            "order_action IN ('ENTRY_BUY', 'EXIT_CLOSE')",
            name=op.f("ck_paper_orders_action_valid"),
        ),
        sa.CheckConstraint("qty > 0", name=op.f("ck_paper_orders_qty_positive")),
        sa.CheckConstraint(
            "status IN ('pending', 'filled', 'rejected', 'cancelled')",
            name=op.f("ck_paper_orders_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_paper_orders_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["risk_eval_id"],
            ["risk_gate_evaluations.id"],
            name=op.f("fk_paper_orders_risk_eval_id_risk_gate_evaluations"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_paper_orders")),
        sa.UniqueConstraint("idempotency_key", name=op.f("uq_paper_orders_idempotency_key")),
    )
    op.create_index(op.f("ix_paper_orders_user_id"), "paper_orders", ["user_id"], unique=False)

    op.create_table(
        "paper_positions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("instrument", sa.String(length=16), nullable=False),
        sa.Column("option_type", sa.String(length=4), nullable=False),
        sa.Column("strike_price", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("avg_entry_price", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("stop_loss_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("target_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("exit_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("costs_inr", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("realized_pnl_inr", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("qty > 0", name=op.f("ck_paper_positions_qty_positive")),
        sa.CheckConstraint(
            "status IN ('open', 'closed', 'expired', 'squared_off')",
            name=op.f("ck_paper_positions_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_paper_positions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_paper_positions")),
    )
    op.create_index(
        op.f("ix_paper_positions_user_id"), "paper_positions", ["user_id"], unique=False
    )
    op.create_index(op.f("ix_paper_positions_status"), "paper_positions", ["status"], unique=False)

    op.create_table(
        "trade_journal_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("paper_position_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("execution_mode", sa.String(length=16), nullable=False),
        sa.Column("setup_tag", sa.String(length=64), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("post_trade_notes", sa.Text(), nullable=True),
        sa.Column("emotion_tag", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "execution_mode IN ('paper', 'manual_live_log')",
            name=op.f("ck_trade_journal_entries_mode_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_trade_journal_entries_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["paper_position_id"],
            ["paper_positions.id"],
            name=op.f("fk_trade_journal_entries_paper_position_id_paper_positions"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_trade_journal_entries")),
    )
    op.create_index(
        op.f("ix_trade_journal_entries_user_id"),
        "trade_journal_entries",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_trade_journal_entries_user_id"), table_name="trade_journal_entries")
    op.drop_table("trade_journal_entries")

    op.drop_index(op.f("ix_paper_positions_status"), table_name="paper_positions")
    op.drop_index(op.f("ix_paper_positions_user_id"), table_name="paper_positions")
    op.drop_table("paper_positions")

    op.drop_index(op.f("ix_paper_orders_user_id"), table_name="paper_orders")
    op.drop_table("paper_orders")

    op.drop_index(op.f("ix_risk_gate_evaluations_user_id"), table_name="risk_gate_evaluations")
    op.drop_table("risk_gate_evaluations")

    op.drop_table("risk_profiles")
