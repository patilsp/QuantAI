"""Phase 2 market data infrastructure: instrument_master, market_candles, feed_health_events.

Revision ID: 0003_market_data_infra
Revises: 0002_auth_sessions_profiles
Create Date: 2026-12-01 02:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_market_data_infra"
down_revision: str | None = "0002_auth_sessions_profiles"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "instrument_master",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("exchange", sa.String(length=16), nullable=False),
        sa.Column("segment", sa.String(length=16), nullable=False),
        sa.Column("security_id", sa.String(length=32), nullable=False),
        sa.Column("underlying", sa.String(length=16), nullable=False),
        sa.Column("instrument_type", sa.String(length=16), nullable=False),
        sa.Column("trading_symbol", sa.String(length=64), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("strike_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("option_type", sa.String(length=4), nullable=True),
        sa.Column("lot_size", sa.Integer(), nullable=True),
        sa.Column("tick_size", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.CheckConstraint(
            "underlying IN ('NIFTY', 'BANKNIFTY', 'INDIAVIX')",
            name=op.f("ck_instrument_master_underlying_valid"),
        ),
        sa.CheckConstraint(
            "option_type IS NULL OR option_type IN ('CE', 'PE')",
            name=op.f("ck_instrument_master_option_type_valid"),
        ),
        sa.CheckConstraint(
            "schema_version > 0",
            name=op.f("ck_instrument_master_schema_version_positive"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_instrument_master")),
        sa.UniqueConstraint(
            "exchange",
            "segment",
            "security_id",
            "valid_from",
            name=op.f("uq_instrument_master_identity_window"),
        ),
    )
    op.create_index("ix_instrument_master_underlying", "instrument_master", ["underlying"])
    op.create_index("ix_instrument_master_expiry_date", "instrument_master", ["expiry_date"])

    op.create_table(
        "market_candles",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("instrument_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("timeframe", sa.String(length=8), nullable=False),
        sa.Column("open", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("high", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("low", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("close", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("volume", sa.BigInteger(), nullable=True),
        sa.Column("open_interest", sa.BigInteger(), nullable=True),
        sa.Column("candle_exchange_ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.CheckConstraint(
            "timeframe IN ('1m', '5m', '15m', '1d')",
            name=op.f("ck_market_candles_timeframe_valid"),
        ),
        sa.CheckConstraint(
            "schema_version > 0",
            name=op.f("ck_market_candles_schema_version_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instrument_master.id"],
            name=op.f("fk_market_candles_instrument_id_instrument_master"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_market_candles")),
        sa.UniqueConstraint(
            "instrument_id",
            "timeframe",
            "candle_exchange_ts",
            name=op.f("uq_market_candles_bar_key"),
        ),
    )
    op.create_index(
        "ix_market_candles_instrument_tf_ts",
        "market_candles",
        ["instrument_id", "timeframe", "candle_exchange_ts"],
    )

    op.create_table(
        "feed_health_events",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("feed_status", sa.String(length=24), nullable=False),
        sa.Column("data_quality", sa.String(length=24), nullable=False),
        sa.Column("clock_skew_ms", sa.Integer(), nullable=True),
        sa.Column("reconnect_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "details_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_feed_health_events")),
    )
    op.create_index(
        "ix_feed_health_events_occurred_at",
        "feed_health_events",
        ["occurred_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_feed_health_events_occurred_at", table_name="feed_health_events")
    op.drop_table("feed_health_events")
    op.drop_index("ix_market_candles_instrument_tf_ts", table_name="market_candles")
    op.drop_table("market_candles")
    op.drop_index("ix_instrument_master_expiry_date", table_name="instrument_master")
    op.drop_index("ix_instrument_master_underlying", table_name="instrument_master")
    op.drop_table("instrument_master")
