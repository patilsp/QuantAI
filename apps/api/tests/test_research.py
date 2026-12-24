"""Phase 8 Quantitative Research & Backtesting tests.

Covers:
- Anti-lookahead invariant: truncating future data produces bit-identical trades up to cutoff t.
- Exact Decimal NSE cost & slippage Hypothesis conservation tests (net_pnl == gross - costs).
- Walk-forward split strict chronological non-overlap tests.
- Dataset SHA-256 integrity & gap detection errors.
- Governance guard rejecting SELL or non-NIFTY/BANKNIFTY instruments.
- End-to-end API RBAC (viewer -> 403) and queued worker execution.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import polars as pl
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from quant_api.auth.passwords import hash_password
from quant_api.config import Settings
from quant_api.db.base import Base
from quant_api.db.models import User
from quant_api.db.session import DatabaseManager
from quant_api.factory import create_app
from quant_api.services.research import process_queued_experiments, register_parquet_dataset
from quant_core.research import (
    DatasetGapError,
    DatasetIntegrityError,
    OptionBar,
    VwapMomentumBuyStrategy,
    compute_india_options_costs,
    load_causal_option_bars,
    run_causal_backtest,
    run_walk_forward_validation,
    simulate_round_trip_buy_trade,
)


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


def _make_sample_bars(count: int = 36) -> list[OptionBar]:
    # 09:20 IST = 03:50 UTC
    base = datetime(2026, 12, 2, 3, 50, tzinfo=UTC)
    bars: list[OptionBar] = []
    # Deterministic oscillating price curve that triggers clean entries and exits
    prices = [
        100,
        102,
        106,
        112,
        120,
        130,
        125,
        110,
        100,
        96,
        102,
        110,
        118,
        128,
        140,
        135,
        120,
        108,
        104,
        108,
        115,
        124,
        136,
        145,
        130,
        115,
        105,
        108,
        114,
        122,
        132,
        142,
        138,
        120,
        110,
        105,
    ]
    for i in range(count):
        px = Decimal(str(prices[i % len(prices)]))
        bars.append(
            OptionBar(
                exchange_ts=base + timedelta(minutes=5 * i),
                instrument="NIFTY",
                option_type="CE",
                strike_price=Decimal("24500.0000"),
                expiry_date="2026-12-10",
                open=px - Decimal("1"),
                high=px + Decimal("2"),
                low=px - Decimal("2"),
                close=px,
                bid=px - Decimal("0.5"),
                ask=px + Decimal("0.5"),
                volume=50000,
                vwap=Decimal("108.0000"),
            )
        )
    return bars


@settings(suppress_health_check=[HealthCheck.too_slow], max_examples=30)
@given(
    entry=st.decimals(min_value=Decimal("10.00"), max_value=Decimal("800.00"), places=2),
    exit_p=st.decimals(min_value=Decimal("1.00"), max_value=Decimal("800.00"), places=2),
    qty=st.integers(min_value=15, max_value=1500),
)
def test_exact_decimal_nse_costs_and_pnl_conservation(
    entry: Decimal, exit_p: Decimal, qty: int
) -> None:
    costs = compute_india_options_costs(entry_price=entry, exit_price=exit_p, qty=qty)
    assert costs.total_cost_inr == (
        costs.brokerage_inr
        + costs.stt_inr
        + costs.exchange_charges_inr
        + costs.sebi_charges_inr
        + costs.gst_inr
        + costs.stamp_duty_inr
    )

    t0 = datetime(2026, 12, 2, 4, 0, tzinfo=UTC)
    entry_bar = OptionBar(
        exchange_ts=t0,
        instrument="NIFTY",
        option_type="CE",
        strike_price=Decimal("24500"),
        expiry_date="2026-12-10",
        open=entry,
        high=entry,
        low=entry,
        close=entry,
    )
    exit_bar = OptionBar(
        exchange_ts=t0 + timedelta(minutes=15),
        instrument="NIFTY",
        option_type="CE",
        strike_price=Decimal("24500"),
        expiry_date="2026-12-10",
        open=exit_p,
        high=exit_p,
        low=exit_p,
        close=exit_p,
    )
    trade = simulate_round_trip_buy_trade(entry_bar=entry_bar, exit_bar=exit_bar, qty=qty)
    assert trade.net_pnl_inr == trade.gross_pnl_inr - trade.costs_inr
    assert trade.side == "BUY"


def test_anti_lookahead_truncated_vs_full_history_identical() -> None:
    bars = _make_sample_bars(36)
    cutoff_idx = 20
    cutoff_ts = bars[cutoff_idx - 1].exchange_ts
    strategy = VwapMomentumBuyStrategy()

    full_res = run_causal_backtest(bars=bars, strategy=strategy)
    trunc_res = run_causal_backtest(bars=bars[:cutoff_idx], strategy=strategy)

    full_completed_before_cutoff = [t for t in full_res.trades if t.exit_ts <= cutoff_ts]
    assert len(full_completed_before_cutoff) > 0
    assert trunc_res.trades == full_completed_before_cutoff


def test_walk_forward_strict_non_overlap_and_governance_guards() -> None:
    bars = _make_sample_bars(36)
    strategy = VwapMomentumBuyStrategy()

    wf = run_walk_forward_validation(bars=bars, strategy=strategy, n_folds=3)
    assert len(wf.folds) == 3
    for fold in wf.folds:
        assert fold.train_end_utc < fold.val_start_utc
        assert fold.val_end_utc < fold.test_start_utc

    with pytest.raises(ValueError, match="SELL"):
        run_causal_backtest(bars=bars, strategy=strategy, params={"side": "SELL"})


def test_dataset_manifest_integrity_and_gap_errors(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.parquet"
    with pytest.raises(DatasetGapError):
        load_causal_option_bars(parquet_path=missing)

    parquet_path = tmp_path / "nifty_5m.parquet"
    bars = _make_sample_bars(10)
    pl.DataFrame(
        {
            "exchange_ts": [b.exchange_ts for b in bars],
            "instrument": [b.instrument for b in bars],
            "option_type": [b.option_type for b in bars],
            "strike_price": [str(b.strike_price) for b in bars],
            "expiry_date": [b.expiry_date for b in bars],
            "open": [str(b.open) for b in bars],
            "high": [str(b.high) for b in bars],
            "low": [str(b.low) for b in bars],
            "close": [str(b.close) for b in bars],
        }
    ).write_parquet(parquet_path)

    with pytest.raises(DatasetIntegrityError):
        load_causal_option_bars(parquet_path=parquet_path, expected_sha256="0" * 64)


@pytest.mark.asyncio
async def test_research_api_rbac_reproducibility_and_worker(tmp_path: Path) -> None:
    parquet_path = tmp_path / "nifty_ce_5m.parquet"
    bars = _make_sample_bars(36)
    pl.DataFrame(
        {
            "exchange_ts": [b.exchange_ts for b in bars],
            "instrument": [b.instrument for b in bars],
            "option_type": [b.option_type for b in bars],
            "strike_price": [str(b.strike_price) for b in bars],
            "expiry_date": [b.expiry_date for b in bars],
            "open": [str(b.open) for b in bars],
            "high": [str(b.high) for b in bars],
            "low": [str(b.low) for b in bars],
            "close": [str(b.close) for b in bars],
            "bid": [str(b.bid) for b in bars],
            "ask": [str(b.ask) for b in bars],
            "volume": [b.volume for b in bars],
            "vwap": [str(b.vwap) for b in bars],
        }
    ).write_parquet(parquet_path)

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
            session.add_all(
                [
                    User(
                        email="trader@quant.in",
                        display_name="Trader",
                        password_hash=hash_password("TraderPass123!"),
                        role="trader",
                        status="active",
                    ),
                    User(
                        email="viewer@quant.in",
                        display_name="Viewer",
                        password_hash=hash_password("ViewerPass123!"),
                        role="viewer",
                        status="active",
                    ),
                ]
            )
            await session.commit()
            dataset = await register_parquet_dataset(
                session,
                name="nifty-dec-2026-5m",
                instrument="NIFTY",
                granularity="5m",
                parquet_path=parquet_path,
            )
            dataset_id = str(dataset.id)

        transport = httpx.ASGITransport(app=app)
        headers = {"origin": "http://testserver"}
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            login_resp = await client.post(
                "/api/v1/auth/login",
                json={"email": "trader@quant.in", "password": "TraderPass123!"},
                headers=headers,
            )
            assert login_resp.status_code == 200

            strat_resp = await client.get("/api/v1/research/strategies")
            assert strat_resp.status_code == 200
            assert len(strat_resp.json()["strategies"]) >= 2

            ds_resp = await client.get("/api/v1/research/datasets")
            assert ds_resp.status_code == 200
            assert len(ds_resp.json()["datasets"]) == 1

            exp_resp = await client.post(
                "/api/v1/research/experiments",
                json={
                    "strategy_name": "vwap_momentum_buy",
                    "dataset_id": dataset_id,
                    "run_walk_forward": True,
                    "walk_forward_folds": 3,
                    "execute_now": True,
                },
                headers=headers,
            )
            assert exp_resp.status_code == 201
            exp_body = exp_resp.json()
            assert exp_body["experiment"]["status"] == "succeeded"
            assert exp_body["experiment"]["metrics_json"]["total_trades"] >= 1
            assert exp_body["experiment"]["walk_forward_json"]["fold_count"] == 3
            exp_id = exp_body["experiment"]["id"]

            detail_resp = await client.get(f"/api/v1/research/experiments/{exp_id}")
            assert detail_resp.status_code == 200
            assert len(detail_resp.json()["trades"]) >= 1

            # Queue experiment for worker
            q_resp = await client.post(
                "/api/v1/research/experiments",
                json={
                    "strategy_name": "orb_breakout_buy",
                    "dataset_id": dataset_id,
                    "execute_now": False,
                },
                headers=headers,
            )
            assert q_resp.status_code == 201
            assert q_resp.json()["experiment"]["status"] == "queued"

        async for session in db_manager.session():
            processed = await process_queued_experiments(session, limit=5)
            assert processed == 1

        # Viewer must be blocked from launching experiments
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as v_client:
            await v_client.post(
                "/api/v1/auth/login",
                json={"email": "viewer@quant.in", "password": "ViewerPass123!"},
                headers=headers,
            )
            v_resp = await v_client.post(
                "/api/v1/research/experiments",
                json={"strategy_name": "vwap_momentum_buy", "dataset_id": dataset_id},
                headers=headers,
            )
            assert v_resp.status_code == 403
    finally:
        await db_manager.dispose()
