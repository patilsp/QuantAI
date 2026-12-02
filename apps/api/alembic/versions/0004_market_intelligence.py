"""Phase 3 market intelligence snapshots: intraday_levels and indicator_snapshots.

Revision ID: 0004_market_intelligence
Revises: 0003_market_data_infra
Create Date: 2026-12-02 05:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_market_intelligence"
down_revision: str | None = "0003_market_data_infra"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "intraday_levels",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("instrument_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("trade_date_ist", sa.Date(), nullable=False),
        sa.Column("prev_day_high", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("prev_day_low", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("prev_day_close", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("or_15m_high", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("or_15m_low", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("or_30m_high", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("or_30m_low", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("session_vwap", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instrument_master.id"],
            name=op.f("fk_intraday_levels_instrument_id_instrument_master"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_intraday_levels")),
        sa.UniqueConstraint(
            "instrument_id",
            "trade_date_ist",
            name=op.f("uq_intraday_levels_instrument_date"),
        ),
    )
    op.create_index("ix_intraday_levels_trade_date_ist", "intraday_levels", ["trade_date_ist"])

    op.create_table(
        "indicator_snapshots",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("instrument_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("timeframe", sa.String(length=8), nullable=False),
        sa.Column("bar_exchange_ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("indicators_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("data_quality", sa.String(length=24), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "timeframe IN ('1m', '5m', '15m', '1d')",
            name=op.f("ck_indicator_snapshots_timeframe_valid"),
        ),
        sa.CheckConstraint(
            "schema_version > 0",
            name=op.f("ck_indicator_snapshots_schema_version_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instrument_master.id"],
            name=op.f("fk_indicator_snapshots_instrument_id_instrument_master"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_indicator_snapshots")),
    )
    op.create_index(
        "ix_indicator_snapshots_inst_tf_ts",
        "indicator_snapshots",
        ["instrument_id", "timeframe", "bar_exchange_ts"],
    )


def downgrade() -> None:
    op.drop_index("ix_indicator_snapshots_inst_tf_ts", table_name="indicator_snapshots")
    op.drop_table("indicator_snapshots")
    op.drop_index("ix_intraday_levels_trade_date_ist", table_name="intraday_levels")
    op.drop_table("intraday_levels")
