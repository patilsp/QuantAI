"""Phase 9 Risk Guardian, Paper Trading & Trade Journal tests.

Covers:
- 100% branch coverage across every RiskBlockReason.
- Hypothesis property tests on exact-Decimal position sizing.
- DB NOT NULL constraint proving PaperOrder cannot bypass RiskGateEvaluation.
- Idempotency-Key replay returning original order without duplication.
- 422 RISK_GATE_BLOCKED on stale feed and manual_halt.
- Clock-injected 15:15 IST auto-square-off and Trade Journal CRUD.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal

import httpx
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from sqlalchemy.exc import IntegrityError

from quant_api.auth.passwords import hash_password
from quant_api.config import Settings
from quant_api.db.base import Base
from quant_api.db.models import PaperOrder, User
from quant_api.db.session import DatabaseManager
from quant_api.factory import create_app
from quant_api.services.paper_trading import auto_square_off_open_positions
from quant_core.enums import DataQuality
from quant_core.risk import (
    RiskBlockReason,
    RiskEvaluationInput,
    RiskLimits,
    compute_max_buy_quantity,
    evaluate_risk_gate,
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


class _FixedClock:
    def __init__(self, dt: datetime) -> None:
        self._dt = dt

    def now_utc(self) -> datetime:
        return self._dt


def _valid_eval_input() -> RiskEvaluationInput:
    # 2026-12-02 (Wednesday) 10:30 IST = 05:00 UTC
    return RiskEvaluationInput(
        instrument="NIFTY",
        qty=75,
        entry_price=Decimal("120.00"),
        stop_loss_price=Decimal("105.00"),
        data_quality=DataQuality.VALID,
        now_utc=datetime(2026, 12, 2, 5, 0, tzinfo=UTC),
        clock_skew_ms=100,
        realized_pnl_today_inr=Decimal("0.00"),
        trades_taken_today=0,
        open_positions_count=0,
        consecutive_losses=0,
        currently_deployed_inr=Decimal("0.00"),
        contract_is_liquid=True,
    )


def test_risk_guardian_all_block_reasons_covered() -> None:
    limits = RiskLimits()
    base = _valid_eval_input()

    ok = evaluate_risk_gate(request=base, limits=limits)
    assert ok.is_allowed is True
    assert ok.reasons == ()

    # Trigger every single RiskBlockReason
    assert (
        RiskBlockReason.MANUAL_HALT
        in evaluate_risk_gate(request=base, limits=RiskLimits(manual_halt=True)).reasons
    )
    assert (
        RiskBlockReason.UNSUPPORTED_INSTRUMENT
        in evaluate_risk_gate(
            request=replace(base, instrument="FINNIFTY"),
            limits=limits,
        ).reasons
    )
    assert (
        RiskBlockReason.DATA_QUALITY
        in evaluate_risk_gate(
            request=replace(base, data_quality=DataQuality.STALE),
            limits=limits,
        ).reasons
    )
    assert (
        RiskBlockReason.MARKET_SESSION
        in evaluate_risk_gate(
            # 15:20 IST = 09:50 UTC (past 15:15 IST cutoff)
            request=replace(base, now_utc=datetime(2026, 12, 2, 9, 50, tzinfo=UTC)),
            limits=limits,
        ).reasons
    )
    assert (
        RiskBlockReason.CLOCK_SKEW
        in evaluate_risk_gate(
            request=replace(base, clock_skew_ms=5000),
            limits=limits,
        ).reasons
    )
    assert (
        RiskBlockReason.DAILY_LOSS_LIMIT
        in evaluate_risk_gate(
            request=replace(base, realized_pnl_today_inr=Decimal("-3500.00")),
            limits=limits,
        ).reasons
    )
    assert (
        RiskBlockReason.MAX_TRADES_PER_DAY
        in evaluate_risk_gate(
            request=replace(base, trades_taken_today=5),
            limits=limits,
        ).reasons
    )
    assert (
        RiskBlockReason.MAX_CONCURRENT_POSITIONS
        in evaluate_risk_gate(
            request=replace(base, open_positions_count=2),
            limits=limits,
        ).reasons
    )
    assert (
        RiskBlockReason.MAX_CONSECUTIVE_LOSSES
        in evaluate_risk_gate(
            request=replace(base, consecutive_losses=3),
            limits=limits,
        ).reasons
    )
    assert (
        RiskBlockReason.CONTRACT_LIQUIDITY
        in evaluate_risk_gate(
            request=replace(base, contract_is_liquid=False),
            limits=limits,
        ).reasons
    )
    assert (
        RiskBlockReason.DEPLOYMENT_CAP
        in evaluate_risk_gate(
            request=replace(base, currently_deployed_inr=Decimal("28000.00")),
            limits=limits,
        ).reasons
    )
    assert (
        RiskBlockReason.RISK_BUDGET
        in evaluate_risk_gate(
            request=replace(base, stop_loss_price=Decimal("50.00")),
            limits=limits,
        ).reasons
    )


@settings(suppress_health_check=[HealthCheck.too_slow], max_examples=30)
@given(
    entry=st.decimals(min_value=Decimal("20.00"), max_value=Decimal("500.00"), places=2),
    sl_offset=st.decimals(min_value=Decimal("2.00"), max_value=Decimal("40.00"), places=2),
)
def test_position_sizing_respects_lot_and_capital_caps(entry: Decimal, sl_offset: Decimal) -> None:
    limits = RiskLimits()
    sl = max(Decimal("1.00"), entry - sl_offset)
    lot = 75
    qty = compute_max_buy_quantity(
        entry_price=entry, stop_loss_price=sl, lot_size=lot, limits=limits
    )
    assert qty % lot == 0
    assert Decimal(qty) * entry <= (
        limits.allocated_capital_inr * limits.max_deployment_pct
    ) / Decimal("100")
    if sl < entry:
        assert Decimal(qty) * (entry - sl) <= limits.max_risk_per_trade_inr


@pytest.mark.asyncio
async def test_paper_order_cannot_bypass_risk_eval_id_constraint() -> None:
    db_manager = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db_manager.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        async for session in db_manager.session():
            user = User(
                email="owner@quant.in",
                display_name="Owner",
                password_hash=hash_password("OwnerPass123!"),
                role="owner_admin",
                status="active",
            )
            session.add(user)
            await session.flush()

            bad_order = PaperOrder(
                user_id=user.id,
                risk_eval_id=None,  # type: ignore[arg-type]
                instrument="NIFTY",
                option_type="CE",
                strike_price=Decimal("24500"),
                expiry_date=date(2026, 12, 10),
                side="BUY",
                product_type="INTRADAY",
                order_action="ENTRY_BUY",
                qty=75,
                status="filled",
                idempotency_key="bypass-attempt",
            )
            session.add(bad_order)
            with pytest.raises(IntegrityError):
                await session.commit()
    finally:
        await db_manager.dispose()


@pytest.mark.asyncio
async def test_paper_trading_api_idempotency_risk_block_square_off_and_journal() -> None:
    db_manager = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db_manager.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Wednesday 10:30 IST = 05:00 UTC (NSE session OPEN)
    clock = _FixedClock(datetime(2026, 12, 2, 5, 0, tzinfo=UTC))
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
        clock=clock,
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

        transport = httpx.ASGITransport(app=app)
        headers = {"origin": "http://testserver"}
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            login = await client.post(
                "/api/v1/auth/login",
                json={"email": "trader@quant.in", "password": "TraderPass123!"},
                headers=headers,
            )
            assert login.status_code == 200

            # Stale feed must be blocked with 422 RISK_GATE_BLOCKED
            stale_resp = await client.post(
                "/api/v1/paper/entries",
                json={
                    "instrument": "NIFTY",
                    "option_type": "CE",
                    "strike_price": 24500,
                    "expiry_date": "2026-12-10",
                    "qty": 75,
                    "reference_price": 120,
                    "stop_loss_price": 105,
                    "data_quality": "stale",
                },
                headers={**headers, "Idempotency-Key": "idem-stale-1"},
            )
            assert stale_resp.status_code == 422
            assert stale_resp.json()["error"]["code"] == "RISK_GATE_BLOCKED"

            # Valid paper entry
            valid_payload = {
                "instrument": "NIFTY",
                "option_type": "CE",
                "strike_price": 24500,
                "expiry_date": "2026-12-10",
                "qty": 75,
                "reference_price": 120,
                "stop_loss_price": 105,
                "data_quality": "valid",
            }
            first = await client.post(
                "/api/v1/paper/entries",
                json=valid_payload,
                headers={**headers, "Idempotency-Key": "idem-valid-1"},
            )
            assert first.status_code == 201
            order_id_1 = first.json()["order"]["id"]
            pos_id = first.json()["position"]["id"]

            # Idempotency replay returns identical order without duplicating
            replay = await client.post(
                "/api/v1/paper/entries",
                json=valid_payload,
                headers={**headers, "Idempotency-Key": "idem-valid-1"},
            )
            assert replay.status_code == 201
            assert replay.json()["order"]["id"] == order_id_1

            # Manual halt blocks new entries immediately
            halt = await client.patch(
                "/api/v1/risk/profile",
                json={"manual_halt": True},
                headers=headers,
            )
            assert halt.status_code == 200
            assert halt.json()["manual_halt"] is True

            blocked = await client.post(
                "/api/v1/paper/entries",
                json=valid_payload,
                headers={**headers, "Idempotency-Key": "idem-halted-2"},
            )
            assert blocked.status_code == 422
            assert "manual_halt" in blocked.json()["error"]["details"]["reasons"]

            # Journal CRUD
            j_create = await client.post(
                "/api/v1/journal",
                json={
                    "paper_position_id": pos_id,
                    "execution_mode": "paper",
                    "setup_tag": "vwap_pullback",
                    "rationale": "Clean MTF bullish alignment above VWAP.",
                },
                headers=headers,
            )
            assert j_create.status_code == 201
            j_id = j_create.json()["id"]

            j_patch = await client.patch(
                f"/api/v1/journal/{j_id}",
                json={"post_trade_notes": "Followed stop-loss discipline."},
                headers=headers,
            )
            assert j_patch.status_code == 200
            assert j_patch.json()["post_trade_notes"] == "Followed stop-loss discipline."

            perf = await client.get("/api/v1/paper/performance")
            assert perf.status_code == 200
            assert perf.json()["open_positions"] == 1

        # Clock-injected 15:15 IST auto-square-off (15:15 IST = 09:45 UTC)
        async for session in db_manager.session():
            squared = await auto_square_off_open_positions(
                session, now_utc=datetime(2026, 12, 2, 9, 45, tzinfo=UTC)
            )
            assert squared == 1
    finally:
        await db_manager.dispose()
