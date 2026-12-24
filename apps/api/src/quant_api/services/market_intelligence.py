"""Market Intelligence compute service bridging Phase 2 candles to pure quant-core indicators."""

from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.db.models import InstrumentMaster, IntradayLevel, MarketCandle
from quant_api.schemas.intelligence import (
    InstrumentIntelligenceResponse,
    MarketOverviewResponse,
    SwingPointResponse,
    TimeframeTrendResponse,
    VixContextResponse,
)
from quant_api.services.market_data import get_feed_health_snapshot
from quant_core.clock import MarketClock, get_nse_session_phase, to_ist
from quant_core.enums import DataQuality, Instrument
from quant_core.indicators import (
    Bar,
    compute_atr,
    compute_ema,
    compute_opening_range,
    compute_previous_day_levels,
    compute_rsi,
    compute_session_vwap,
    detect_swing_points,
    evaluate_mtf_alignment,
)

_PCT_QUANT = Decimal("0.01")
_PRICE_QUANT = Decimal("0.0001")
_TIMEFRAMES: tuple[Literal["1m", "5m", "15m", "1d"], ...] = ("1m", "5m", "15m", "1d")


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


async def _find_index_instrument(
    db: AsyncSession, underlying: Instrument
) -> InstrumentMaster | None:
    return (
        await db.execute(
            select(InstrumentMaster)
            .where(
                InstrumentMaster.underlying == underlying.value,
                InstrumentMaster.segment == "IDX_I",
            )
            .order_by(InstrumentMaster.valid_from.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def _load_bars(
    db: AsyncSession,
    instrument_id: UUID,
    timeframe: Literal["1m", "5m", "15m", "1d"],
    limit: int = 200,
) -> list[Bar]:
    rows = list(
        (
            await db.execute(
                select(MarketCandle)
                .where(
                    MarketCandle.instrument_id == instrument_id,
                    MarketCandle.timeframe == timeframe,
                )
                .order_by(MarketCandle.candle_exchange_ts.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    rows.reverse()
    return [
        Bar(
            exchange_ts=_as_utc(r.candle_exchange_ts),
            open=r.open,
            high=r.high,
            low=r.low,
            close=r.close,
            volume=r.volume,
        )
        for r in rows
    ]


def _compute_day_change(
    spot_close: Decimal | None, prev_close: Decimal | None
) -> tuple[Decimal | None, Decimal | None]:
    if spot_close is None or prev_close is None or prev_close == Decimal("0"):
        return None, None
    change = (spot_close - prev_close).quantize(_PRICE_QUANT, rounding=ROUND_HALF_UP)
    pct = ((change / prev_close) * Decimal("100")).quantize(_PCT_QUANT, rounding=ROUND_HALF_UP)
    return change, pct


def _classify_vix_regime(
    vix: Decimal | None,
) -> Literal["low", "normal", "elevated", "high", "unknown"]:
    if vix is None:
        return "unknown"
    if vix < Decimal("12"):
        return "low"
    if vix < Decimal("16"):
        return "normal"
    if vix < Decimal("22"):
        return "elevated"
    return "high"


async def compute_instrument_intelligence(
    *,
    db: AsyncSession,
    clock: MarketClock,
    underlying: Instrument,
    data_quality: DataQuality | None = None,
    persist_levels: bool = True,
) -> InstrumentIntelligenceResponse:
    """Compute full intraday intelligence for NIFTY or BANKNIFTY from persisted candles."""
    now_utc = clock.now_utc()
    trade_date_ist = to_ist(now_utc).date()
    session_phase = get_nse_session_phase(now_utc)
    if data_quality is None:
        _, data_quality, _, _, _ = await get_feed_health_snapshot(db=db, clock=clock)

    instrument = await _find_index_instrument(db, underlying)
    if instrument is None:
        return InstrumentIntelligenceResponse(
            instrument=underlying,
            trade_date_ist=trade_date_ist,
            data_quality=data_quality,
            session_phase=session_phase,
            or_15m_state="unknown",
            mtf_consensus="insufficient_data",
            mtf_timeframes=[
                TimeframeTrendResponse(timeframe=tf, direction="insufficient_data")
                for tf in _TIMEFRAMES
            ],
            recent_swings=[],
            computed_at_utc=now_utc,
        )

    bars_by_tf: dict[Literal["1m", "5m", "15m", "1d"], list[Bar]] = {}
    for tf in _TIMEFRAMES:
        bars_by_tf[tf] = await _load_bars(db, instrument.id, tf)

    primary_intraday = bars_by_tf["5m"] or bars_by_tf["1m"]
    daily_bars = bars_by_tf["1d"]

    prev_levels = compute_previous_day_levels(daily_bars, current_trade_date_ist=trade_date_ist)
    or_levels = compute_opening_range(primary_intraday, session_date_ist=trade_date_ist)
    vwap_res = compute_session_vwap(primary_intraday, session_date_ist=trade_date_ist)
    mtf = evaluate_mtf_alignment(bars_by_tf)

    closes_5m = [b.close for b in primary_intraday]
    ema_9 = compute_ema(closes_5m, 9)[-1] if closes_5m else None
    ema_21 = compute_ema(closes_5m, 21)[-1] if closes_5m else None
    atr_14 = compute_atr(primary_intraday, 14)[-1] if primary_intraday else None
    rsi_14 = compute_rsi(closes_5m, 14)[-1] if closes_5m else None
    swings = detect_swing_points(primary_intraday, lookback=2)[-6:]

    spot_close = closes_5m[-1] if closes_5m else (daily_bars[-1].close if daily_bars else None)
    day_change, day_change_pct = _compute_day_change(spot_close, prev_levels.prev_day_close)

    if persist_levels:
        existing = (
            await db.execute(
                select(IntradayLevel).where(
                    IntradayLevel.instrument_id == instrument.id,
                    IntradayLevel.trade_date_ist == trade_date_ist,
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            db.add(
                IntradayLevel(
                    instrument_id=instrument.id,
                    trade_date_ist=trade_date_ist,
                    prev_day_high=prev_levels.prev_day_high,
                    prev_day_low=prev_levels.prev_day_low,
                    prev_day_close=prev_levels.prev_day_close,
                    or_15m_high=or_levels.or_15m_high,
                    or_15m_low=or_levels.or_15m_low,
                    or_30m_high=or_levels.or_30m_high,
                    or_30m_low=or_levels.or_30m_low,
                    session_vwap=vwap_res.vwap,
                    computed_at=now_utc,
                )
            )
        else:
            existing.prev_day_high = prev_levels.prev_day_high
            existing.prev_day_low = prev_levels.prev_day_low
            existing.prev_day_close = prev_levels.prev_day_close
            existing.or_15m_high = or_levels.or_15m_high
            existing.or_15m_low = or_levels.or_15m_low
            existing.or_30m_high = or_levels.or_30m_high
            existing.or_30m_low = or_levels.or_30m_low
            existing.session_vwap = vwap_res.vwap
            existing.computed_at = now_utc
        await db.flush()

    return InstrumentIntelligenceResponse(
        instrument=underlying,
        trade_date_ist=trade_date_ist,
        data_quality=data_quality,
        session_phase=session_phase,
        spot_close=spot_close,
        day_change=day_change,
        day_change_pct=day_change_pct,
        session_vwap=vwap_res.vwap,
        vwap_reason=vwap_res.reason,
        prev_day_high=prev_levels.prev_day_high,
        prev_day_low=prev_levels.prev_day_low,
        prev_day_close=prev_levels.prev_day_close,
        or_15m_high=or_levels.or_15m_high,
        or_15m_low=or_levels.or_15m_low,
        or_30m_high=or_levels.or_30m_high,
        or_30m_low=or_levels.or_30m_low,
        or_15m_state=or_levels.breakout_state_15m,
        ema_9=ema_9,
        ema_21=ema_21,
        atr_14=atr_14,
        rsi_14=rsi_14,
        mtf_consensus=mtf.consensus,
        mtf_timeframes=[
            TimeframeTrendResponse(
                timeframe=t.timeframe,
                direction=t.direction,
                last_close=t.last_close,
                ema_fast=t.ema_fast,
                ema_slow=t.ema_slow,
            )
            for t in mtf.timeframes
        ],
        recent_swings=[
            SwingPointResponse(
                exchange_ts=s.exchange_ts,
                kind=s.kind,
                price=s.price,
            )
            for s in swings
        ],
        computed_at_utc=now_utc,
    )


async def compute_vix_context(
    *,
    db: AsyncSession,
    clock: MarketClock,
    data_quality: DataQuality | None = None,
) -> VixContextResponse:
    """Compute INDIAVIX context-only volatility snapshot."""
    now_utc = clock.now_utc()
    trade_date_ist = to_ist(now_utc).date()
    session_phase = get_nse_session_phase(now_utc)
    if data_quality is None:
        _, data_quality, _, _, _ = await get_feed_health_snapshot(db=db, clock=clock)

    vix_inst = await _find_index_instrument(db, Instrument.INDIAVIX)
    if vix_inst is None:
        return VixContextResponse(
            data_quality=data_quality,
            session_phase=session_phase,
            regime="unknown",
            computed_at_utc=now_utc,
        )

    bars_5m = await _load_bars(db, vix_inst.id, "5m", limit=50)
    daily_bars = await _load_bars(db, vix_inst.id, "1d", limit=10)
    prev_levels = compute_previous_day_levels(daily_bars, current_trade_date_ist=trade_date_ist)
    spot_close = bars_5m[-1].close if bars_5m else (daily_bars[-1].close if daily_bars else None)
    day_change, day_change_pct = _compute_day_change(spot_close, prev_levels.prev_day_close)

    return VixContextResponse(
        data_quality=data_quality,
        session_phase=session_phase,
        spot_close=spot_close,
        prev_day_close=prev_levels.prev_day_close,
        day_change=day_change,
        day_change_pct=day_change_pct,
        regime=_classify_vix_regime(spot_close),
        computed_at_utc=now_utc,
    )


async def compute_market_overview(
    *,
    db: AsyncSession,
    clock: MarketClock,
) -> MarketOverviewResponse:
    now_utc = clock.now_utc()
    trade_date_ist = to_ist(now_utc).date()
    session_phase = get_nse_session_phase(now_utc)
    _, data_quality, _, _, _ = await get_feed_health_snapshot(db=db, clock=clock)

    nifty = await compute_instrument_intelligence(
        db=db, clock=clock, underlying=Instrument.NIFTY, data_quality=data_quality
    )
    banknifty = await compute_instrument_intelligence(
        db=db, clock=clock, underlying=Instrument.BANKNIFTY, data_quality=data_quality
    )
    vix = await compute_vix_context(db=db, clock=clock, data_quality=data_quality)

    return MarketOverviewResponse(
        trade_date_ist=trade_date_ist,
        data_quality=data_quality,
        session_phase=session_phase,
        nifty=nifty,
        banknifty=banknifty,
        indiavix=vix,
        computed_at_utc=now_utc,
    )
