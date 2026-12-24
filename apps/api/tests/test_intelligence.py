"""Phase 3 tests: pure indicators, Hypothesis invariants, and Market Intelligence APIs."""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from sqlalchemy import select

from quant_api.cli.provision_owner import provision_owner_user
from quant_api.config import Settings
from quant_api.db.base import Base
from quant_api.db.models import FeedHealthEvent, InstrumentMaster, IntradayLevel, MarketCandle
from quant_api.db.session import DatabaseManager
from quant_api.factory import create_app
from quant_core.enums import DataQuality, FeedStatus
from quant_core.indicators import (
    Bar,
    compute_atr,
    compute_ema,
    compute_opening_range,
    compute_previous_day_levels,
    compute_rsi,
    compute_session_vwap,
    compute_sma,
    detect_swing_points,
    evaluate_mtf_alignment,
)


class FixedClock:
    def __init__(self, dt: datetime) -> None:
        self._dt = dt

    def now_utc(self) -> datetime:
        return self._dt


class OfflineRedisManager:
    async def ping(self) -> tuple[bool, float | None, str | None]:
        return False, None, "redis_unreachable"

    async def close(self) -> None:
        return None


def _make_bar(utc_dt: datetime, price: str, volume: int | None = None) -> Bar:
    p = Decimal(price)
    return Bar(
        exchange_ts=utc_dt,
        open=p,
        high=p + Decimal("10"),
        low=p - Decimal("10"),
        close=p,
        volume=volume,
    )


def test_session_vwap_handles_valid_volume_and_null_index_volume() -> None:
    session_date = date(2026, 12, 2)
    # 03:45 UTC == 09:15 IST
    t0 = datetime(2026, 12, 2, 3, 45, tzinfo=UTC)
    bars_no_vol = [
        _make_bar(t0, "24500", volume=None),
        _make_bar(t0 + timedelta(minutes=5), "24520", volume=0),
    ]
    res_null = compute_session_vwap(bars_no_vol, session_date_ist=session_date)
    assert res_null.vwap is None
    assert res_null.reason == "volume_unavailable"

    bars_with_vol = [
        _make_bar(t0, "100", volume=100),
        _make_bar(t0 + timedelta(minutes=5), "110", volume=300),
    ]
    res_ok = compute_session_vwap(bars_with_vol, session_date_ist=session_date)
    # Typical prices are 100 and 110 -> (100*100 + 110*300)/400 = 107.5000
    assert res_ok.vwap == Decimal("107.5000")
    assert res_ok.cumulative_volume == 400
    assert res_ok.reason is None


def test_opening_range_15m_and_30m_and_breakout_state() -> None:
    session_date = date(2026, 12, 2)
    # 09:15, 09:20, 09:35, 10:00 IST -> UTC minus 5:30
    bars = [
        Bar(
            datetime(2026, 12, 2, 3, 45, tzinfo=UTC),
            Decimal("24500"),
            Decimal("24550"),
            Decimal("24480"),
            Decimal("24520"),
        ),
        Bar(
            datetime(2026, 12, 2, 3, 50, tzinfo=UTC),
            Decimal("24520"),
            Decimal("24540"),
            Decimal("24490"),
            Decimal("24530"),
        ),
        Bar(
            datetime(2026, 12, 2, 4, 5, tzinfo=UTC),
            Decimal("24530"),
            Decimal("24580"),
            Decimal("24510"),
            Decimal("24560"),
        ),
        Bar(
            datetime(2026, 12, 2, 4, 30, tzinfo=UTC),
            Decimal("24560"),
            Decimal("24600"),
            Decimal("24550"),
            Decimal("24590"),
        ),
    ]
    or_res = compute_opening_range(bars, session_date_ist=session_date)
    assert or_res.or_15m_high == Decimal("24550")
    assert or_res.or_15m_low == Decimal("24480")
    assert or_res.or_30m_high == Decimal("24580")
    assert or_res.or_30m_low == Decimal("24480")
    assert or_res.breakout_state_15m == "above"


def test_moving_averages_atr_rsi_swings_and_pdh_pdl() -> None:
    closes = [Decimal(str(100 + i)) for i in range(25)]
    sma5 = compute_sma(closes, 5)
    assert sma5[:4] == [None, None, None, None]
    assert sma5[4] == Decimal("102.0000")

    ema9 = compute_ema(closes, 9)
    assert ema9[:8] == [None] * 8
    assert ema9[-1] is not None

    t0 = datetime(2026, 12, 2, 3, 45, tzinfo=UTC)
    bars = [_make_bar(t0 + timedelta(minutes=5 * i), str(100 + i)) for i in range(25)]
    atr14 = compute_atr(bars, 14)
    assert atr14[:13] == [None] * 13
    assert atr14[-1] is not None and atr14[-1] > Decimal("0")

    rsi14 = compute_rsi(closes, 14)
    assert rsi14[:14] == [None] * 14
    assert rsi14[-1] == Decimal("100.00")

    daily = [
        Bar(
            datetime(2026, 12, 1, 9, 30, tzinfo=UTC),
            Decimal("24400"),
            Decimal("24520"),
            Decimal("24350"),
            Decimal("24480"),
        ),
        Bar(
            datetime(2026, 12, 2, 9, 30, tzinfo=UTC),
            Decimal("24500"),
            Decimal("24700"),
            Decimal("24490"),
            Decimal("24650"),
        ),
    ]
    pd = compute_previous_day_levels(daily, current_trade_date_ist=date(2026, 12, 2))
    assert pd.prev_day_high == Decimal("24520")
    assert pd.prev_day_low == Decimal("24350")
    assert pd.prev_day_close == Decimal("24480")

    # Swing high in middle of 5-bar sequence
    swing_bars = [
        _make_bar(t0 + timedelta(minutes=5 * i), p)
        for i, p in enumerate(["100", "110", "130", "115", "105"])
    ]
    swings = detect_swing_points(swing_bars, lookback=2)
    assert any(s.kind == "swing_high" and s.price == Decimal("140") for s in swings)


def test_mtf_alignment_bullish_and_insufficient_data() -> None:
    t0 = datetime(2026, 12, 2, 3, 45, tzinfo=UTC)
    uptrend = [_make_bar(t0 + timedelta(minutes=i), str(24000 + i * 5)) for i in range(30)]
    aligned = evaluate_mtf_alignment({"1m": uptrend, "5m": uptrend, "15m": [], "1d": []})
    assert aligned.consensus == "aligned_bullish"
    assert aligned.timeframes[2].direction == "insufficient_data"


@settings(suppress_health_check=[HealthCheck.too_slow], max_examples=30)
@given(
    st.lists(
        st.decimals(min_value=Decimal("10"), max_value=Decimal("50000"), places=2),
        min_size=16,
        max_size=30,
    )
)
def test_property_rsi_always_bounded_between_0_and_100(prices: list[Decimal]) -> None:
    rsi = compute_rsi(prices, 14)
    assert all(val is None for val in rsi[:14])
    for val in rsi[14:]:
        assert val is not None
        assert Decimal("0") <= val <= Decimal("100")


@pytest.fixture
async def intelligence_api_env() -> AsyncIterator[tuple[AsyncClient, DatabaseManager]]:
    db_manager = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db_manager.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    now_utc = datetime(2026, 12, 2, 5, 30, 0, tzinfo=UTC)  # 11:00 IST
    app = create_app(
        settings=Settings(quant_env="test", quant_log_format="console", quant_log_level="WARNING"),
        db_manager=db_manager,
        redis_manager=OfflineRedisManager(),  # type: ignore[arg-type]
        clock=FixedClock(now_utc),
    )

    async for session in db_manager.session():
        await provision_owner_user(
            db=session,
            email="owner@quant.in",
            display_name="Owner",
            password="OwnerStrongPassword!123",
        )
        nifty = InstrumentMaster(
            exchange="NSE",
            segment="IDX_I",
            security_id="13",
            underlying="NIFTY",
            instrument_type="INDEX",
            trading_symbol="NIFTY 50",
            valid_from=date(2026, 12, 2),
        )
        vix = InstrumentMaster(
            exchange="NSE",
            segment="IDX_I",
            security_id="21",
            underlying="INDIAVIX",
            instrument_type="INDEX",
            trading_symbol="INDIA VIX",
            valid_from=date(2026, 12, 2),
        )
        session.add_all([nifty, vix])
        await session.flush()

        # Seed prior daily bar + 25 intraday 5m bars for NIFTY
        session.add(
            MarketCandle(
                instrument_id=nifty.id,
                timeframe="1d",
                open=Decimal("24400.0000"),
                high=Decimal("24520.0000"),
                low=Decimal("24360.0000"),
                close=Decimal("24480.0000"),
                volume=None,
                open_interest=None,
                candle_exchange_ts=datetime(2026, 12, 1, 9, 30, tzinfo=UTC),
                received_ts=datetime(2026, 12, 1, 9, 31, tzinfo=UTC),
            )
        )
        t_start = datetime(2026, 12, 2, 3, 45, tzinfo=UTC)
        for i in range(25):
            base_px = Decimal("24500.0000") + Decimal(i * 4)
            session.add(
                MarketCandle(
                    instrument_id=nifty.id,
                    timeframe="5m",
                    open=base_px,
                    high=base_px + Decimal("8.0000"),
                    low=base_px - Decimal("5.0000"),
                    close=base_px + Decimal("3.0000"),
                    volume=None,
                    open_interest=None,
                    candle_exchange_ts=t_start + timedelta(minutes=5 * i),
                    received_ts=t_start + timedelta(minutes=5 * i, seconds=1),
                )
            )
        session.add(
            MarketCandle(
                instrument_id=vix.id,
                timeframe="5m",
                open=Decimal("13.8000"),
                high=Decimal("14.1000"),
                low=Decimal("13.7000"),
                close=Decimal("14.0000"),
                volume=None,
                open_interest=None,
                candle_exchange_ts=datetime(2026, 12, 2, 5, 25, tzinfo=UTC),
                received_ts=datetime(2026, 12, 2, 5, 25, 1, tzinfo=UTC),
            )
        )
        session.add(
            FeedHealthEvent(
                feed_status=FeedStatus.CONNECTED.value,
                data_quality=DataQuality.VALID.value,
                clock_skew_ms=90,
                reconnect_count=0,
                details_json={},
                occurred_at=now_utc - timedelta(seconds=2),
            )
        )
        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client, db_manager

    await db_manager.dispose()


async def test_intelligence_endpoints_allowlist_and_level_persistence(
    intelligence_api_env: tuple[AsyncClient, DatabaseManager],
) -> None:
    client, db_manager = intelligence_api_env

    # Unauthenticated returns 401
    assert (await client.get("/api/v1/intelligence/overview")).status_code == 401

    await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@quant.in", "password": "OwnerStrongPassword!123"},
    )

    # Disallowed instruments rejected with 400 UNSUPPORTED_INSTRUMENT
    for bad in ("INDIAVIX", "RELIANCE", "FINNIFTY"):
        bad_res = await client.get(f"/api/v1/intelligence/{bad}")
        assert bad_res.status_code == 400
        assert bad_res.json()["error"]["code"] == "UNSUPPORTED_INSTRUMENT"

    # NIFTY intelligence returns indicators, null VWAP (no index volume), and X-Data-Quality
    nifty_res = await client.get("/api/v1/intelligence/NIFTY")
    assert nifty_res.status_code == 200
    assert nifty_res.headers["x-data-quality"] == "valid"
    body = nifty_res.json()
    assert body["instrument"] == "NIFTY"
    assert body["session_vwap"] is None
    assert body["vwap_reason"] == "volume_unavailable"
    assert Decimal(body["prev_day_high"]) == Decimal("24520.0000")
    assert body["or_15m_state"] == "above"
    assert body["ema_9"] is not None
    assert body["ema_21"] is not None
    assert body["atr_14"] is not None
    assert body["rsi_14"] is not None
    assert body["mtf_consensus"] == "aligned_bullish"

    # Overview + VIX context-only endpoint
    ov_res = await client.get("/api/v1/intelligence/overview")
    assert ov_res.status_code == 200
    ov = ov_res.json()
    assert ov["indiavix"]["context_only"] is True
    assert ov["indiavix"]["regime"] == "normal"
    assert ov["banknifty"]["spot_close"] is None

    # IntradayLevel persisted idempotently
    async for session in db_manager.session():
        levels = (await session.execute(select(IntradayLevel))).scalars().all()
        assert len(levels) == 1
