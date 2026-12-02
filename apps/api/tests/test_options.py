"""Phase 7 Options Intelligence tests.

Covers:
- Hypothesis property tests: Black-Scholes put-call parity, Greek sign bounds, IV inversion.
- 0DTE T -> 0 null safety.
- Pure OI analytics (PCR, OI walls, Max Pain, ATM straddle) and missing-value None preservation.
- Bid-ask spread liquidity screening and deterministic buy-side contract selection.
- DhanHQ v2 Option Chain fixture parsing, RL001 retry, and Polars ZSTD Parquet archival.
- Authenticated Options REST APIs (/expiries, /chain, /candidates) + X-Data-Quality + 400 checks.
"""

from __future__ import annotations

import math
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
from broker_dhan.option_chain import (
    DhanOptionChainClient,
    parse_dhan_option_chain_response,
)
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from quant_core.options import (
    OptionQuoteInput,
    black_scholes_price,
    compute_bid_ask_spread_pct,
    compute_black_scholes_greeks,
    compute_chain_analytics,
    is_contract_liquid,
    select_buy_candidates,
    solve_implied_volatility,
)

from quant_api.auth.passwords import hash_password
from quant_api.config import Settings
from quant_api.db.base import Base
from quant_api.db.models import User
from quant_api.db.session import DatabaseManager
from quant_api.factory import create_app
from quant_api.services.options import ingest_option_chain_snapshot


class _OfflineRedis:
    async def ping(self) -> bool:
        return False

    async def get(self, _key: str) -> None:
        return None

    async def set(self, _key: str, _value: str, ex: int | None = None) -> None:
        return None

    async def delete(self, _key: str) -> None:
        return None

    async def close(self) -> None:
        return None


@settings(suppress_health_check=[HealthCheck.too_slow], max_examples=30)
@given(
    spot=st.floats(min_value=15000.0, max_value=60000.0, allow_nan=False, allow_infinity=False),
    strike_ratio=st.floats(min_value=0.90, max_value=1.10, allow_nan=False, allow_infinity=False),
    tte=st.floats(min_value=0.005, max_value=0.25, allow_nan=False, allow_infinity=False),
    sigma=st.floats(min_value=0.08, max_value=0.80, allow_nan=False, allow_infinity=False),
)
def test_black_scholes_put_call_parity_and_greek_bounds(
    spot: float, strike_ratio: float, tte: float, sigma: float
) -> None:
    strike = round(spot * strike_ratio, 2)
    rate = 0.065

    c = black_scholes_price(
        spot=spot, strike=strike, time_to_expiry_years=tte, rate=rate, sigma=sigma, option_type="CE"
    )
    p = black_scholes_price(
        spot=spot, strike=strike, time_to_expiry_years=tte, rate=rate, sigma=sigma, option_type="PE"
    )
    assert c is not None and p is not None
    expected_diff = spot - strike * math.exp(-rate * tte)
    assert abs((c - p) - expected_diff) < 1e-4

    # IV inversion round-trip when option has meaningful time value (non-zero vega)
    disc = math.exp(-rate * tte)
    intrinsic = max(0.0, spot - strike * disc)
    if c - intrinsic > 1e-2:
        solved_iv = solve_implied_volatility(
            market_price=c,
            spot=spot,
            strike=strike,
            time_to_expiry_years=tte,
            rate=rate,
            option_type="CE",
        )
        assert solved_iv is not None
        assert abs(solved_iv - sigma) < 1e-3

    ce_g = compute_black_scholes_greeks(
        spot=Decimal(str(round(spot, 4))),
        strike=Decimal(str(strike)),
        time_to_expiry_years=tte,
        option_type="CE",
        rate=rate,
        sigma=sigma,
    )
    pe_g = compute_black_scholes_greeks(
        spot=Decimal(str(round(spot, 4))),
        strike=Decimal(str(strike)),
        time_to_expiry_years=tte,
        option_type="PE",
        rate=rate,
        sigma=sigma,
    )
    assert ce_g.delta is not None and Decimal("0") <= ce_g.delta <= Decimal("1")
    assert pe_g.delta is not None and Decimal("-1") <= pe_g.delta <= Decimal("0")
    assert ce_g.gamma is not None and ce_g.gamma >= Decimal("0")
    assert ce_g.vega is not None and ce_g.vega >= Decimal("0")


def test_black_scholes_t_zero_returns_none_cleanly() -> None:
    greeks = compute_black_scholes_greeks(
        spot=Decimal("24500"),
        strike=Decimal("24500"),
        time_to_expiry_years=0.0,
        option_type="CE",
        market_price=Decimal("25.00"),
    )
    assert greeks.iv is None
    assert greeks.delta is None
    assert greeks.gamma is None


def test_oi_analytics_liquidity_and_buy_selector_preserve_nulls() -> None:
    quotes = [
        OptionQuoteInput(
            strike_price=Decimal("24400"),
            option_type="CE",
            ltp=Decimal("180.00"),
            bid=Decimal("179.50"),
            ask=Decimal("180.50"),
            volume=25000,
            oi=120000,
            delta=Decimal("0.62"),
            iv=Decimal("0.14"),
        ),
        OptionQuoteInput(
            strike_price=Decimal("24500"),
            option_type="CE",
            ltp=Decimal("110.00"),
            bid=Decimal("109.50"),
            ask=Decimal("110.50"),
            volume=60000,
            oi=250000,
            delta=Decimal("0.51"),
            iv=Decimal("0.135"),
        ),
        OptionQuoteInput(
            strike_price=Decimal("24500"),
            option_type="PE",
            ltp=Decimal("105.00"),
            bid=Decimal("104.50"),
            ask=Decimal("105.50"),
            volume=55000,
            oi=300000,
            delta=Decimal("-0.49"),
            iv=Decimal("0.138"),
        ),
        # Illiquid wide-spread / missing bid-ask strike must be excluded
        OptionQuoteInput(
            strike_price=Decimal("24550"),
            option_type="CE",
            ltp=Decimal("85.00"),
            bid=None,
            ask=None,
            volume=100,
            oi=500,
            delta=Decimal("0.45"),
        ),
    ]

    assert compute_bid_ask_spread_pct(bid=None, ask=Decimal("100")) is None
    liquid_bad, spread_bad, reasons_bad = is_contract_liquid(
        ltp=Decimal("85"), bid=None, ask=None, volume=100, oi=500
    )
    assert liquid_bad is False
    assert spread_bad is None
    assert "missing_or_invalid_bid_ask" in reasons_bad

    summary = compute_chain_analytics(spot_price=Decimal("24505"), quotes=quotes)
    assert summary.atm_strike == Decimal("24500")
    assert summary.atm_straddle_price == Decimal("215.0000")
    assert summary.call_oi_wall == Decimal("24500")
    assert summary.put_oi_wall == Decimal("24500")
    assert summary.pcr_oi is not None and summary.pcr_oi > Decimal("0")
    assert summary.max_pain_strike == Decimal("24500")

    candidates = select_buy_candidates(
        spot_price=Decimal("24505"),
        option_type="CE",
        quotes=quotes,
    )
    strikes = [c.strike_price for c in candidates]
    assert Decimal("24500") in strikes
    assert Decimal("24550") not in strikes  # illiquid excluded


@pytest.mark.asyncio
async def test_dhan_option_chain_client_fixture_and_rl001_retry() -> None:
    attempts = 0
    fixture: dict[str, Any] = {
        "data": {
            "last_price": 24510.25,
            "oc": {
                "24500.000000": {
                    "ce": {
                        "last_price": 120.5,
                        "top_bid_price": 120.0,
                        "top_ask_price": 121.0,
                        "volume": 50000,
                        "oi": 220000,
                        "previous_oi": 200000,
                        "implied_volatility": 0.14,
                        "greeks": {"delta": 0.52, "gamma": 0.001, "theta": -12.0, "vega": 8.5},
                    },
                    "pe": {
                        "last_price": 112.0,
                        "top_bid_price": 0,  # missing/zero bid must become None
                        "top_ask_price": 113.0,
                        "volume": 48000,
                        "oi": 260000,
                        "previous_oi": 250000,
                    },
                }
            },
        }
    }

    def handler(_req: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, text='{"errorCode":"RL001"}')
        return httpx.Response(200, json=fixture)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = DhanOptionChainClient(
            client_id="test-client",
            access_token="test-token",
            min_interval_seconds=0.01,
            http_client=http_client,
        )
        snap = await client.fetch_option_chain(
            underlying="NIFTY",
            underlying_scrip=13,
            expiry_date=date(2026, 12, 10),
        )
    assert attempts == 2
    assert snap.spot_price == Decimal("24510.25")
    assert len(snap.legs) == 2
    pe_leg = next(leg for leg in snap.legs if leg.option_type == "PE")
    assert pe_leg.bid is None  # 0 bid preserved as None


@pytest.mark.asyncio
async def test_options_api_endpoints_and_parquet_archive(tmp_path: Path) -> None:
    db_manager = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db_manager.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    settings = Settings(
        quant_env="test",
        quant_log_format="console",
        quant_log_level="WARNING",
        quant_cors_origins=["http://testserver"],
    )
    app = create_app(
        settings=settings,
        db_manager=db_manager,
        redis_manager=_OfflineRedis(),  # type: ignore[arg-type]
    )
    try:
        async for session in db_manager.session():
            session.add(
                User(
                    email="trader@quant.in",
                    display_name="Trader",
                    password_hash=hash_password("TraderPass123!"),
                    role="trader",
                    status="active",
                )
            )
            await session.commit()

            parsed = parse_dhan_option_chain_response(
                underlying="NIFTY",
                expiry_date=date(2026, 12, 10),
                received_ts=datetime(2026, 12, 2, 5, 30, tzinfo=UTC),
                payload={
                    "data": {
                        "last_price": 24505.0,
                        "oc": {
                            "24500": {
                                "ce": {
                                    "last_price": 125.0,
                                    "top_bid_price": 124.5,
                                    "top_ask_price": 125.5,
                                    "volume": 80000,
                                    "oi": 310000,
                                    "previous_oi": 290000,
                                },
                                "pe": {
                                    "last_price": 118.0,
                                    "top_bid_price": 117.5,
                                    "top_ask_price": 118.5,
                                    "volume": 75000,
                                    "oi": 340000,
                                    "previous_oi": 320000,
                                },
                            }
                        },
                    }
                },
            )
            await ingest_option_chain_snapshot(
                session,
                parsed=parsed,
                data_quality="valid",
                archive_dir=tmp_path,
            )

        parquet_files = list(tmp_path.rglob("*.parquet"))
        assert len(parquet_files) == 1

        transport = httpx.ASGITransport(app=app)
        headers = {"origin": "http://testserver"}
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            login_resp = await client.post(
                "/api/v1/auth/login",
                json={"email": "trader@quant.in", "password": "TraderPass123!"},
                headers=headers,
            )
            assert login_resp.status_code == 200

            exp_resp = await client.get("/api/v1/options/NIFTY/expiries")
            assert exp_resp.status_code == 200
            assert exp_resp.json()["expiries"] == ["2026-12-10"]

            chain_resp = await client.get("/api/v1/options/NIFTY/chain?expiry=2026-12-10")
            assert chain_resp.status_code == 200
            assert chain_resp.headers["x-data-quality"] == "valid"
            chain_body = chain_resp.json()
            assert chain_body["atm_strike"] == "24500.0000"
            assert len(chain_body["quotes"]) == 2

            cand_resp = await client.get(
                "/api/v1/options/NIFTY/candidates?option_type=CE&expiry=2026-12-10"
            )
            assert cand_resp.status_code == 200
            assert cand_resp.headers["x-data-quality"] == "valid"
            assert len(cand_resp.json()["candidates"]) == 1
            assert cand_resp.json()["candidates"][0]["side"] == "BUY"

            bad_resp = await client.get("/api/v1/options/FINNIFTY/expiries")
            assert bad_resp.status_code == 400
            assert bad_resp.json()["error"]["code"] == "UNSUPPORTED_INSTRUMENT"
    finally:
        await db_manager.dispose()
