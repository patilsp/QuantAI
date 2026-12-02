"""Phase 4 news intelligence: news_sources and news_items.

Revision ID: 0005_news_intelligence
Revises: 0004_market_intelligence
Create Date: 2026-12-02 05:30:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_news_intelligence"
down_revision: str | None = "0004_market_intelligence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "news_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("source_tier", sa.String(length=24), nullable=False),
        sa.Column("base_url", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("poll_interval_sec", sa.Integer(), nullable=False, server_default=sa.text("300")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_tier IN ('official', 'tier1_wire', 'secondary')",
            name=op.f("ck_news_sources_source_tier_valid"),
        ),
        sa.CheckConstraint(
            "poll_interval_sec > 0",
            name=op.f("ck_news_sources_poll_interval_positive"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_news_sources")),
        sa.UniqueConstraint("name", name=op.f("uq_news_sources_name")),
    )

    op.create_table(
        "news_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dedupe_key", sa.String(length=64), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("raw_payload_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("published_ts", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "instruments_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("impact_level", sa.String(length=16), nullable=False),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("corroboration_count", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("ai_summary", sa.Text(), nullable=True),
        sa.Column("ai_model", sa.String(length=64), nullable=True),
        sa.Column("schema_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.CheckConstraint(
            "impact_level IN ('high', 'medium', 'low', 'unknown')",
            name=op.f("ck_news_items_impact_level_valid"),
        ),
        sa.CheckConstraint(
            "verification_status IN ('verified_official', 'corroborated', 'unverified')",
            name=op.f("ck_news_items_verification_status_valid"),
        ),
        sa.CheckConstraint(
            "schema_version > 0",
            name=op.f("ck_news_items_schema_version_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["news_sources.id"],
            name=op.f("fk_news_items_source_id_news_sources"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_news_items")),
        sa.UniqueConstraint("dedupe_key", name=op.f("uq_news_items_dedupe_key")),
    )
    op.create_index("ix_news_items_source_id", "news_items", ["source_id"])
    op.create_index("ix_news_items_received_ts", "news_items", ["received_ts"])
    op.create_index("ix_news_items_impact_level", "news_items", ["impact_level"])


def downgrade() -> None:
    op.drop_index("ix_news_items_impact_level", table_name="news_items")
    op.drop_index("ix_news_items_received_ts", table_name="news_items")
    op.drop_index("ix_news_items_source_id", table_name="news_items")
    op.drop_table("news_items")
    op.drop_table("news_sources")
