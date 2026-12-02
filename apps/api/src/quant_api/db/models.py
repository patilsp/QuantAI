"""Database models for Quant AI (Migrations 0001 and 0002).

All timestamps are UTC TIMESTAMPTZ. Financial columns strictly use NUMERIC — never float.
Portable SQLAlchemy 2 variants (`JSON`/`JSONB`, `Uuid`, `String`/`INET`) keep
PostgreSQL DDL authoritative while enabling real async SQLite integration tests.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from quant_core.enums import Role, UserStatus
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON
from uuid6 import uuid7

from quant_api.db.base import Base, TimestampMixin, utc_now

JSON_VARIANT = JSON().with_variant(JSONB, "postgresql")
INET_VARIANT = String(64).with_variant(INET, "postgresql")


class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            f"role IN ('{Role.OWNER_ADMIN.value}', '{Role.TRADER.value}', '{Role.VIEWER.value}')",
            name="role_valid",
        ),
        CheckConstraint(
            f"status IN ('{UserStatus.ACTIVE.value}', '{UserStatus.SUSPENDED.value}', "
            f"'{UserStatus.INVITED.value}')",
            name="status_valid",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default=Role.VIEWER.value)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=UserStatus.INVITED.value
    )
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(INET_VARIANT, nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class UserProfile(Base):
    __tablename__ = "user_profiles"
    __table_args__ = (
        CheckConstraint("initial_capital_inr > 0", name="initial_capital_positive"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    initial_capital_inr: Mapped[Decimal] = mapped_column(
        Numeric(18, 2),
        nullable=False,
        default=Decimal("100000.00"),
    )
    timezone: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="Asia/Kolkata",
    )
    notification_prefs_json: Mapped[dict[str, Any]] = mapped_column(
        JSON_VARIANT,
        nullable=False,
        default=dict,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )


class UserCredentialVault(Base):
    __tablename__ = "user_credentials_vault"
    __table_args__ = (
        CheckConstraint("key_version > 0", name="key_version_positive"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    key_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )


class SystemMetadata(Base):
    __tablename__ = "system_metadata"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        CheckConstraint("schema_version > 0", name="schema_version_positive"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        Identity(always=True),
        primary_key=True,
    )
    event_type: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    actor_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
        index=True,
    )


class InstrumentMaster(Base):
    __tablename__ = "instrument_master"
    __table_args__ = (
        CheckConstraint(
            "underlying IN ('NIFTY', 'BANKNIFTY', 'INDIAVIX')",
            name="underlying_valid",
        ),
        CheckConstraint(
            "option_type IS NULL OR option_type IN ('CE', 'PE')",
            name="option_type_valid",
        ),
        CheckConstraint("schema_version > 0", name="schema_version_positive"),
        UniqueConstraint(
            "exchange",
            "segment",
            "security_id",
            "valid_from",
            name="identity_window",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    segment: Mapped[str] = mapped_column(String(16), nullable=False)
    security_id: Mapped[str] = mapped_column(String(32), nullable=False)
    underlying: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    instrument_type: Mapped[str] = mapped_column(String(16), nullable=False)
    trading_symbol: Mapped[str] = mapped_column(String(64), nullable=False)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    strike_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    option_type: Mapped[str | None] = mapped_column(String(4), nullable=True)
    lot_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tick_size: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="dhanhq_v2")
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class MarketCandle(Base):
    __tablename__ = "market_candles"
    __table_args__ = (
        CheckConstraint("timeframe IN ('1m', '5m', '15m', '1d')", name="timeframe_valid"),
        CheckConstraint("schema_version > 0", name="schema_version_positive"),
        UniqueConstraint("instrument_id", "timeframe", "candle_exchange_ts", name="bar_key"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        Identity(always=True),
        primary_key=True,
    )
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instrument_master.id", ondelete="CASCADE"),
        nullable=False,
    )
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False)
    open: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    open_interest: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    candle_exchange_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="dhanhq_v2")
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class FeedHealthEvent(Base):
    __tablename__ = "feed_health_events"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        Identity(always=True),
        primary_key=True,
    )
    feed_status: Mapped[str] = mapped_column(String(24), nullable=False)
    data_quality: Mapped[str] = mapped_column(String(24), nullable=False)
    clock_skew_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reconnect_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
        index=True,
    )


class IntradayLevel(Base):
    __tablename__ = "intraday_levels"
    __table_args__ = (
        UniqueConstraint("instrument_id", "trade_date_ist", name="instrument_date"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instrument_master.id", ondelete="CASCADE"),
        nullable=False,
    )
    trade_date_ist: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    prev_day_high: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    prev_day_low: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    prev_day_close: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    or_15m_high: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    or_15m_low: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    or_30m_high: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    or_30m_low: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    session_vwap: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class IndicatorSnapshot(Base):
    __tablename__ = "indicator_snapshots"
    __table_args__ = (
        CheckConstraint("timeframe IN ('1m', '5m', '15m', '1d')", name="timeframe_valid"),
        CheckConstraint("schema_version > 0", name="schema_version_positive"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        Identity(always=True),
        primary_key=True,
    )
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instrument_master.id", ondelete="CASCADE"),
        nullable=False,
    )
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False)
    bar_exchange_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    indicators_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False)
    data_quality: Mapped[str] = mapped_column(String(24), nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class NewsSource(Base, TimestampMixin):
    __tablename__ = "news_sources"
    __table_args__ = (
        CheckConstraint(
            "source_tier IN ('official', 'tier1_wire', 'secondary')",
            name="source_tier_valid",
        ),
        CheckConstraint("poll_interval_sec > 0", name="poll_interval_positive"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    source_tier: Mapped[str] = mapped_column(String(24), nullable=False)
    base_url: Mapped[str] = mapped_column(Text, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    poll_interval_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=300)


class NewsItem(Base):
    __tablename__ = "news_items"
    __table_args__ = (
        CheckConstraint(
            "impact_level IN ('high', 'medium', 'low', 'unknown')",
            name="impact_level_valid",
        ),
        CheckConstraint(
            "verification_status IN ('verified_official', 'corroborated', 'unverified')",
            name="verification_status_valid",
        ),
        CheckConstraint("schema_version > 0", name="schema_version_positive"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    source_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("news_sources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dedupe_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    raw_payload_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False)
    published_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    instruments_json: Mapped[list[str]] = mapped_column(
        JSON_VARIANT, nullable=False, default=list
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    impact_level: Mapped[str] = mapped_column(
        String(16), nullable=False, default="unknown", index=True
    )
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="unverified"
    )
    corroboration_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class AlertRule(Base, TimestampMixin):
    __tablename__ = "alert_rules"
    __table_args__ = (
        CheckConstraint(
            "rule_type IN ('price', 'technical', 'news', 'volatility', 'system_health')",
            name="rule_type_valid",
        ),
        CheckConstraint(
            "instrument IS NULL OR instrument IN ('NIFTY', 'BANKNIFTY', 'INDIAVIX')",
            name="instrument_valid",
        ),
        CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'info')",
            name="severity_valid",
        ),
        CheckConstraint("cooldown_seconds >= 60", name="cooldown_min"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(24), nullable=False)
    instrument: Mapped[str | None] = mapped_column(String(16), nullable=True)
    condition_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    channels_json: Mapped[list[str]] = mapped_column(JSON_VARIANT, nullable=False, default=list)
    cooldown_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=300)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AlertEvent(Base):
    __tablename__ = "alert_events"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'fired', 'suppressed', 'expired', 'resolved')",
            name="status_valid",
        ),
        CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'info')",
            name="severity_valid",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    rule_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("alert_rules.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dedupe_key: Mapped[str] = mapped_column(String(96), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    trigger_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False)
    data_quality: Mapped[str] = mapped_column(String(16), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AlertDelivery(Base):
    __tablename__ = "alert_deliveries"
    __table_args__ = (
        CheckConstraint(
            "channel IN ('in_app', 'browser', 'telegram', 'email')",
            name="channel_valid",
        ),
        CheckConstraint(
            "delivery_status IN ('pending', 'sent', 'failed')",
            name="status_valid",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    event_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("alert_events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed', 'timed_out', 'cancelled')",
            name="status_valid",
        ),
        CheckConstraint(
            "trigger_type IN ('manual', 'scheduled', 'event')",
            name="trigger_type_valid",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_name: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    trigger_type: Mapped[str] = mapped_column(String(24), nullable=False, default="manual")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued", index=True)
    model_id: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    input_snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    token_input: Mapped[int | None] = mapped_column(Integer, nullable=True)
    token_output: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MarketAssessment(Base):
    __tablename__ = "market_assessments"
    __table_args__ = (
        CheckConstraint(
            "verdict IN ('bullish', 'bearish', 'neutral', 'no_signal', 'insufficient_data')",
            name="verdict_valid",
        ),
        CheckConstraint(
            "confidence_band IN ('low', 'medium', 'high', 'none')",
            name="confidence_valid",
        ),
        CheckConstraint(
            "data_quality IN ('fresh', 'delayed', 'stale', 'unavailable')",
            name="data_quality_valid",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    agent_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("agent_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    instrument: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    verdict: Mapped[str] = mapped_column(String(24), nullable=False)
    confidence_band: Mapped[str] = mapped_column(String(16), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False)
    data_quality: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )


class AgentApprovalRequest(Base):
    __tablename__ = "agent_approval_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending_review', 'approved_by_human', 'rejected_by_human', 'expired')",
            name="status_valid",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    agent_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("agent_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    proposal_type: Mapped[str] = mapped_column(String(32), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending_review", index=True
    )
    reviewed_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class OptionChainSnapshot(Base):
    __tablename__ = "option_chain_snapshots"
    __table_args__ = (
        CheckConstraint("underlying IN ('NIFTY', 'BANKNIFTY')", name="underlying_valid"),
        CheckConstraint("schema_version > 0", name="schema_version_positive"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        Identity(always=True),
        primary_key=True,
    )
    underlying: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    spot_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    snapshot_exchange_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    atm_strike: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    atm_straddle_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    pcr_oi: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    pcr_volume: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    max_pain_strike: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    data_quality: Mapped[str] = mapped_column(String(16), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="dhanhq_v2")
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class OptionContractQuote(Base):
    __tablename__ = "option_contract_quotes"
    __table_args__ = (
        CheckConstraint("option_type IN ('CE', 'PE')", name="option_type_valid"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        Identity(always=True),
        primary_key=True,
    )
    snapshot_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        ForeignKey("option_chain_snapshots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    instrument_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instrument_master.id", ondelete="SET NULL"),
        nullable=True,
    )
    strike_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    option_type: Mapped[str] = mapped_column(String(4), nullable=False)
    ltp: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    bid: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    ask: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    spread_pct: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    oi: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    oi_change: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    iv: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    delta: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    gamma: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    theta: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    vega: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    is_liquid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class ResearchDataset(Base):
    __tablename__ = "research_datasets"
    __table_args__ = (
        CheckConstraint("instrument IN ('NIFTY', 'BANKNIFTY')", name="instrument_valid"),
        CheckConstraint("row_count >= 0", name="row_count_nonneg"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    instrument: Mapped[str] = mapped_column(String(16), nullable=False)
    granularity: Mapped[str] = mapped_column(String(16), nullable=False)
    storage_uri: Mapped[str] = mapped_column(Text, nullable=False)
    from_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    to_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    row_count: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ResearchExperiment(Base):
    __tablename__ = "research_experiments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')",
            name="status_valid",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    strategy_name: Mapped[str] = mapped_column(String(80), nullable=False)
    strategy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    git_commit_sha: Mapped[str] = mapped_column(String(40), nullable=False)
    dataset_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_datasets.id", ondelete="CASCADE"),
        nullable=False,
    )
    params_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False)
    cost_model_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued", index=True)
    metrics_json: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    walk_forward_json: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class BacktestTrade(Base):
    __tablename__ = "backtest_trades"
    __table_args__ = (
        CheckConstraint("instrument IN ('NIFTY', 'BANKNIFTY')", name="instrument_valid"),
        CheckConstraint("option_type IN ('CE', 'PE')", name="option_type_valid"),
        CheckConstraint("side IN ('BUY')", name="side_buy_only"),
        CheckConstraint("qty > 0", name="qty_positive"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        Identity(always=True),
        primary_key=True,
    )
    experiment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_experiments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    instrument: Mapped[str] = mapped_column(String(16), nullable=False)
    option_type: Mapped[str] = mapped_column(String(4), nullable=False)
    strike_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    side: Mapped[str] = mapped_column(String(8), nullable=False, default="BUY")
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    entry_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    exit_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    gross_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    costs_inr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    net_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    entry_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    exit_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RiskProfile(Base):
    __tablename__ = "risk_profiles"
    __table_args__ = (
        CheckConstraint("allocated_capital_inr > 0", name="capital_positive"),
        CheckConstraint("max_trades_per_day > 0", name="max_trades_positive"),
        CheckConstraint("max_concurrent_positions > 0", name="max_concurrent_positive"),
        CheckConstraint("max_consecutive_losses > 0", name="max_consec_positive"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    allocated_capital_inr: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("100000.00")
    )
    max_daily_loss_inr: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("3000.00")
    )
    max_risk_per_trade_inr: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("1500.00")
    )
    max_deployment_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("30.00")
    )
    max_trades_per_day: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    max_concurrent_positions: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    max_consecutive_losses: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    manual_halt: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class RiskGateEvaluation(Base):
    __tablename__ = "risk_gate_evaluations"
    __table_args__ = (
        CheckConstraint("decision IN ('allowed', 'blocked')", name="decision_valid"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    reasons_json: Mapped[list[str]] = mapped_column(JSON_VARIANT, nullable=False, default=list)
    input_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class PaperOrder(Base):
    __tablename__ = "paper_orders"
    __table_args__ = (
        CheckConstraint("instrument IN ('NIFTY', 'BANKNIFTY')", name="instrument_valid"),
        CheckConstraint("option_type IN ('CE', 'PE')", name="option_type_valid"),
        CheckConstraint("side IN ('BUY')", name="side_buy_only"),
        CheckConstraint("product_type IN ('INTRADAY')", name="product_intraday_only"),
        CheckConstraint("order_action IN ('ENTRY_BUY', 'EXIT_CLOSE')", name="action_valid"),
        CheckConstraint("qty > 0", name="qty_positive"),
        CheckConstraint(
            "status IN ('pending', 'filled', 'rejected', 'cancelled')", name="status_valid"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    risk_eval_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("risk_gate_evaluations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    instrument: Mapped[str] = mapped_column(String(16), nullable=False)
    option_type: Mapped[str] = mapped_column(String(4), nullable=False)
    strike_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    side: Mapped[str] = mapped_column(String(8), nullable=False, default="BUY")
    product_type: Mapped[str] = mapped_column(String(16), nullable=False, default="INTRADAY")
    order_action: Mapped[str] = mapped_column(String(16), nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    fill_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    costs_inr: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(96), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    filled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PaperPosition(Base):
    __tablename__ = "paper_positions"
    __table_args__ = (
        CheckConstraint("qty > 0", name="qty_positive"),
        CheckConstraint(
            "status IN ('open', 'closed', 'expired', 'squared_off')", name="status_valid"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    instrument: Mapped[str] = mapped_column(String(16), nullable=False)
    option_type: Mapped[str] = mapped_column(String(4), nullable=False)
    strike_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_entry_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    stop_loss_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    target_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    exit_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    costs_inr: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    realized_pnl_inr: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open", index=True)
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TradeJournalEntry(Base, TimestampMixin):
    __tablename__ = "trade_journal_entries"
    __table_args__ = (
        CheckConstraint("execution_mode IN ('paper', 'manual_live_log')", name="mode_valid"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    paper_position_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("paper_positions.id", ondelete="SET NULL"),
        nullable=True,
    )
    execution_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="paper")
    setup_tag: Mapped[str] = mapped_column(String(64), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    post_trade_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    emotion_tag: Mapped[str | None] = mapped_column(String(32), nullable=True)


class EngineeringTask(Base, TimestampMixin):
    __tablename__ = "engineering_tasks"
    __table_args__ = (
        CheckConstraint(
            "task_type IN ('ci_diagnosis', 'dep_update', 'doc_drift', 'issue_triage', 'release_prep')",
            name="type_valid",
        ),
        CheckConstraint(
            "status IN ('queued', 'running', 'awaiting_approval', 'approved', 'rejected', 'completed', 'failed')",
            name="status_valid",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid7)
    task_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="awaiting_approval", index=True
    )
    github_issue_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    github_pr_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    verification_output_json: Mapped[dict[str, Any]] = mapped_column(
        JSON_VARIANT, nullable=False, default=dict
    )
    approved_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
