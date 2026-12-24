"""Phase 7 options intelligence: option_chain_snapshots and option_contract_quotes.

Revision ID: 0008_options_intelligence
Revises: 0007_ai_agent_workforce_and_approvals
Create Date: 2026-12-02 12:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_options_intelligence"
down_revision: str | None = "0007_ai_agent_workforce_and_approvals"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "option_chain_snapshots",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("underlying", sa.String(length=16), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column("spot_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("snapshot_exchange_ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("atm_strike", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("atm_straddle_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("pcr_oi", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("pcr_volume", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("max_pain_strike", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("data_quality", sa.String(length=16), nullable=False),
        sa.Column(
            "source", sa.String(length=32), nullable=False, server_default=sa.text("'dhanhq_v2'")
        ),
        sa.Column("schema_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.CheckConstraint(
            "underlying IN ('NIFTY', 'BANKNIFTY')",
            name=op.f("ck_option_chain_snapshots_underlying_valid"),
        ),
        sa.CheckConstraint(
            "schema_version > 0",
            name=op.f("ck_option_chain_snapshots_schema_version_positive"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_option_chain_snapshots")),
    )
    op.create_index(
        op.f("ix_option_chain_snapshots_underlying_expiry_ts"),
        "option_chain_snapshots",
        ["underlying", "expiry_date", "snapshot_exchange_ts"],
        unique=False,
    )

    op.create_table(
        "option_contract_quotes",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("snapshot_id", sa.BigInteger(), nullable=False),
        sa.Column("instrument_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("strike_price", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("option_type", sa.String(length=4), nullable=False),
        sa.Column("ltp", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("bid", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("ask", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("spread_pct", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("volume", sa.BigInteger(), nullable=True),
        sa.Column("oi", sa.BigInteger(), nullable=True),
        sa.Column("oi_change", sa.BigInteger(), nullable=True),
        sa.Column("iv", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("delta", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("gamma", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("theta", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("vega", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("is_liquid", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.CheckConstraint(
            "option_type IN ('CE', 'PE')",
            name=op.f("ck_option_contract_quotes_option_type_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["snapshot_id"],
            ["option_chain_snapshots.id"],
            name=op.f("fk_option_contract_quotes_snapshot_id_option_chain_snapshots"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instrument_master.id"],
            name=op.f("fk_option_contract_quotes_instrument_id_instrument_master"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_option_contract_quotes")),
    )
    op.create_index(
        op.f("ix_option_contract_quotes_snapshot_id"),
        "option_contract_quotes",
        ["snapshot_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_option_contract_quotes_strike_type"),
        "option_contract_quotes",
        ["snapshot_id", "strike_price", "option_type"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_option_contract_quotes_strike_type"), table_name="option_contract_quotes"
    )
    op.drop_index(
        op.f("ix_option_contract_quotes_snapshot_id"), table_name="option_contract_quotes"
    )
    op.drop_table("option_contract_quotes")

    op.drop_index(
        op.f("ix_option_chain_snapshots_underlying_expiry_ts"),
        table_name="option_chain_snapshots",
    )
    op.drop_table("option_chain_snapshots")
