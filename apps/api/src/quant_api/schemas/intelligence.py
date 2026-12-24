"""Pydantic schemas for Phase 3 Market Intelligence endpoints."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from quant_core.enums import DataQuality, Instrument, SessionPhase


class TimeframeTrendResponse(BaseModel):
    timeframe: Literal["1m", "5m", "15m", "1d"]
    direction: Literal["bullish", "bearish", "neutral", "insufficient_data"]
    last_close: Decimal | None = None
    ema_fast: Decimal | None = None
    ema_slow: Decimal | None = None


class SwingPointResponse(BaseModel):
    exchange_ts: datetime
    kind: Literal["swing_high", "swing_low"]
    price: Decimal


class InstrumentIntelligenceResponse(BaseModel):
    instrument: Instrument
    trade_date_ist: date
    data_quality: DataQuality
    session_phase: SessionPhase
    spot_close: Decimal | None = None
    day_change: Decimal | None = None
    day_change_pct: Decimal | None = None
    session_vwap: Decimal | None = None
    vwap_reason: str | None = None
    prev_day_high: Decimal | None = None
    prev_day_low: Decimal | None = None
    prev_day_close: Decimal | None = None
    or_15m_high: Decimal | None = None
    or_15m_low: Decimal | None = None
    or_30m_high: Decimal | None = None
    or_30m_low: Decimal | None = None
    or_15m_state: Literal["above", "below", "inside", "unknown"]
    ema_9: Decimal | None = None
    ema_21: Decimal | None = None
    atr_14: Decimal | None = None
    rsi_14: Decimal | None = None
    mtf_consensus: Literal["aligned_bullish", "aligned_bearish", "mixed", "insufficient_data"]
    mtf_timeframes: list[TimeframeTrendResponse]
    recent_swings: list[SwingPointResponse]
    computed_at_utc: datetime


class VixContextResponse(BaseModel):
    instrument: Literal[Instrument.INDIAVIX] = Instrument.INDIAVIX
    context_only: Literal[True] = True
    data_quality: DataQuality
    session_phase: SessionPhase
    spot_close: Decimal | None = None
    prev_day_close: Decimal | None = None
    day_change: Decimal | None = None
    day_change_pct: Decimal | None = None
    regime: Literal["low", "normal", "elevated", "high", "unknown"]
    computed_at_utc: datetime


class MarketOverviewResponse(BaseModel):
    trade_date_ist: date
    data_quality: DataQuality
    session_phase: SessionPhase
    nifty: InstrumentIntelligenceResponse
    banknifty: InstrumentIntelligenceResponse
    indiavix: VixContextResponse
    computed_at_utc: datetime
