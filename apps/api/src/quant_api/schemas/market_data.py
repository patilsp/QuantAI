"""Pydantic schemas for Phase 2 market data and DhanHQ feed health endpoints."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from quant_core.enums import DataQuality, FeedStatus, Instrument, OptionType, SessionPhase


class DhanTokenStoreRequest(BaseModel):
    client_id: str = Field(min_length=2, max_length=64)
    access_token: str = Field(min_length=16, max_length=2048)
    ttl_hours: int = Field(default=24, ge=1, le=24)


class DhanTokenStatusResponse(BaseModel):
    provider: Literal["dhanhq_v2"] = "dhanhq_v2"
    configured: bool
    expires_at_utc: datetime | None = None
    is_expired: bool


class DhanSyncRequest(BaseModel):
    sync_instruments: bool = True
    sync_candles: bool = True
    lookback_days: int = Field(default=3, ge=1, le=30)


class DhanSyncResponse(BaseModel):
    instruments_parsed: int
    instruments_inserted: int
    candles_synced: int
    candles_skipped_reason: str | None = None
    synced_at_utc: datetime


class FeedStatusResponse(BaseModel):
    feed_status: FeedStatus
    data_quality: DataQuality
    session_phase: SessionPhase
    clock_skew_ms: int | None = None
    reconnect_count: int
    last_event_utc: datetime | None = None
    dhan_token_configured: bool
    dhan_token_expires_at_utc: datetime | None = None
    dhan_token_expired: bool


class InstrumentSummary(BaseModel):
    id: UUID
    exchange: str
    segment: str
    security_id: str
    underlying: Instrument
    instrument_type: str
    trading_symbol: str
    expiry_date: date | None = None
    strike_price: Decimal | None = None
    option_type: OptionType | None = None
    lot_size: int | None = None
    tick_size: Decimal | None = None
    valid_from: date


class InstrumentListResponse(BaseModel):
    items: list[InstrumentSummary]
    next_cursor: str | None = None


class CandleItem(BaseModel):
    instrument_id: UUID
    timeframe: Literal["1m", "5m", "15m", "1d"]
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int | None = None
    open_interest: int | None = None
    candle_exchange_ts: datetime
    received_ts: datetime
    source: str
    schema_version: int


class CandleListResponse(BaseModel):
    instrument_id: UUID
    timeframe: Literal["1m", "5m", "15m", "1d"]
    data_quality: DataQuality
    items: list[CandleItem]
