"""Phase 9 Paper Trading & Risk Guardian service layer.

Strictly PAPER SIMULATION ONLY — zero live broker order placement.
Every simulated entry passes through deterministic quant_core.risk.evaluate_risk_gate
and persists an immutable RiskGateEvaluation row linked via paper_orders.risk_eval_id.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.db.base import utc_now
from quant_api.db.models import (
    PaperOrder,
    PaperPosition,
    RiskGateEvaluation,
    RiskProfile,
)
from quant_api.errors import AppError
from quant_core.clock import to_ist
from quant_core.enums import DataQuality
from quant_core.research.costs_india import compute_india_options_costs
from quant_core.research.slippage import apply_adverse_slippage
from quant_core.risk import RiskEvaluationInput, RiskLimits, evaluate_risk_gate

_INR_QUANT = Decimal("0.01")
_SQUARE_OFF_IST = time(15, 15)


async def get_or_create_risk_profile(db: AsyncSession, *, user_id: UUID) -> RiskProfile:
    profile = (
        await db.execute(select(RiskProfile).where(RiskProfile.user_id == user_id))
    ).scalar_one_or_none()
    if profile is None:
        profile = RiskProfile(user_id=user_id)
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    return profile


async def update_risk_profile(
    db: AsyncSession,
    *,
    user_id: UUID,
    updates: dict[str, Any],
) -> RiskProfile:
    profile = await get_or_create_risk_profile(db, user_id=user_id)
    allowed_fields = {
        "allocated_capital_inr",
        "max_daily_loss_inr",
        "max_risk_per_trade_inr",
        "max_deployment_pct",
        "max_trades_per_day",
        "max_concurrent_positions",
        "max_consecutive_losses",
        "manual_halt",
    }
    for key, val in updates.items():
        if key in allowed_fields and val is not None:
            setattr(profile, key, val)
    profile.updated_at = utc_now()
    await db.commit()
    await db.refresh(profile)
    return profile


def _profile_to_limits(profile: RiskProfile) -> RiskLimits:
    return RiskLimits(
        allocated_capital_inr=profile.allocated_capital_inr,
        max_daily_loss_inr=profile.max_daily_loss_inr,
        max_risk_per_trade_inr=profile.max_risk_per_trade_inr,
        max_deployment_pct=profile.max_deployment_pct,
        max_trades_per_day=profile.max_trades_per_day,
        max_concurrent_positions=profile.max_concurrent_positions,
        max_consecutive_losses=profile.max_consecutive_losses,
        manual_halt=profile.manual_halt,
    )


async def submit_paper_entry(
    db: AsyncSession,
    *,
    user_id: UUID,
    idempotency_key: str,
    instrument: str,
    option_type: str,
    strike_price: Decimal,
    expiry_date: date,
    qty: int,
    reference_price: Decimal,
    bid: Decimal | None = None,
    ask: Decimal | None = None,
    stop_loss_price: Decimal | None = None,
    target_price: Decimal | None = None,
    data_quality: DataQuality = DataQuality.VALID,
    clock_skew_ms: int = 0,
    contract_is_liquid: bool = True,
    now_utc: datetime | None = None,
) -> tuple[PaperOrder, PaperPosition | None, RiskGateEvaluation]:
    """Evaluate RiskGuardian and execute a simulated BUY INTRADAY paper entry."""
    # Idempotency replay check
    existing_order = (
        await db.execute(
            select(PaperOrder).where(
                PaperOrder.idempotency_key == idempotency_key,
                PaperOrder.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if existing_order is not None:
        existing_eval = (
            await db.execute(
                select(RiskGateEvaluation).where(
                    RiskGateEvaluation.id == existing_order.risk_eval_id
                )
            )
        ).scalar_one()
        existing_pos = (
            await db.execute(
                select(PaperPosition)
                .where(
                    PaperPosition.user_id == user_id,
                    PaperPosition.instrument == existing_order.instrument,
                    PaperPosition.strike_price == existing_order.strike_price,
                    PaperPosition.option_type == existing_order.option_type,
                )
                .order_by(desc(PaperPosition.opened_at))
                .limit(1)
            )
        ).scalar_one_or_none()
        return existing_order, existing_pos, existing_eval

    now = now_utc or datetime.now(UTC)
    profile = await get_or_create_risk_profile(db, user_id=user_id)
    limits = _profile_to_limits(profile)

    # Gather today's intraday risk state for this user
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_positions = (
        (
            await db.execute(
                select(PaperPosition)
                .where(PaperPosition.user_id == user_id, PaperPosition.opened_at >= start_of_day)
                .order_by(desc(PaperPosition.opened_at))
            )
        )
        .scalars()
        .all()
    )

    open_positions = [p for p in today_positions if p.status == "open"]
    closed_positions = [p for p in today_positions if p.realized_pnl_inr is not None]
    realized_today = sum(
        (p.realized_pnl_inr or Decimal("0.00") for p in closed_positions), Decimal("0.00")
    )
    currently_deployed = sum(
        (p.avg_entry_price * Decimal(p.qty) for p in open_positions), Decimal("0.00")
    )

    consec_losses = 0
    for p in closed_positions:
        if (p.realized_pnl_inr or Decimal("0.00")) < Decimal("0"):
            consec_losses += 1
        else:
            break

    fill_price = apply_adverse_slippage(
        reference_price=reference_price,
        is_entry_buy=True,
        bid=bid,
        ask=ask,
    )

    eval_input = RiskEvaluationInput(
        instrument=instrument.upper(),
        qty=qty,
        entry_price=fill_price,
        stop_loss_price=stop_loss_price,
        data_quality=data_quality,
        now_utc=now,
        clock_skew_ms=clock_skew_ms,
        realized_pnl_today_inr=realized_today,
        trades_taken_today=len(today_positions),
        open_positions_count=len(open_positions),
        consecutive_losses=consec_losses,
        currently_deployed_inr=currently_deployed,
        contract_is_liquid=contract_is_liquid,
    )
    gate_result = evaluate_risk_gate(request=eval_input, limits=limits)

    eval_row = RiskGateEvaluation(
        user_id=user_id,
        decision=gate_result.decision,
        reasons_json=[r.value for r in gate_result.reasons],
        input_snapshot_json={
            "instrument": instrument.upper(),
            "option_type": option_type.upper(),
            "strike_price": str(strike_price),
            "qty": qty,
            "fill_price": str(fill_price),
            "data_quality": data_quality.value,
            "realized_pnl_today_inr": str(realized_today),
            "open_positions_count": len(open_positions),
        },
        evaluated_at=now,
    )
    db.add(eval_row)
    await db.flush()

    if not gate_result.is_allowed:
        await db.commit()
        raise AppError(
            status_code=422,
            code="RISK_GATE_BLOCKED",
            message="Paper entry blocked by deterministic Risk Guardian.",
            details={
                "reasons": [r.value for r in gate_result.reasons],
                "risk_eval_id": str(eval_row.id),
            },
        )

    order_row = PaperOrder(
        user_id=user_id,
        risk_eval_id=eval_row.id,
        instrument=instrument.upper(),
        option_type=option_type.upper(),
        strike_price=strike_price,
        expiry_date=expiry_date,
        side="BUY",
        product_type="INTRADAY",
        order_action="ENTRY_BUY",
        qty=qty,
        fill_price=fill_price,
        costs_inr=Decimal("0.00"),
        status="filled",
        idempotency_key=idempotency_key,
        created_at=now,
        filled_at=now,
    )
    position_row = PaperPosition(
        user_id=user_id,
        instrument=instrument.upper(),
        option_type=option_type.upper(),
        strike_price=strike_price,
        expiry_date=expiry_date,
        qty=qty,
        avg_entry_price=fill_price,
        stop_loss_price=stop_loss_price,
        target_price=target_price,
        status="open",
        opened_at=now,
    )
    db.add_all([order_row, position_row])
    await db.commit()
    await db.refresh(order_row)
    await db.refresh(position_row)
    await db.refresh(eval_row)
    return order_row, position_row, eval_row


async def close_paper_position(
    db: AsyncSession,
    *,
    user_id: UUID,
    position_id: UUID,
    exit_reference_price: Decimal,
    bid: Decimal | None = None,
    ask: Decimal | None = None,
    close_status: str = "closed",
    now_utc: datetime | None = None,
) -> PaperPosition:
    pos = (
        await db.execute(
            select(PaperPosition).where(
                PaperPosition.id == position_id,
                PaperPosition.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if pos is None:
        raise AppError(
            status_code=404,
            code="PAPER_POSITION_NOT_FOUND",
            message="Paper position not found.",
        )
    if pos.status != "open":
        raise AppError(
            status_code=409,
            code="PAPER_POSITION_ALREADY_CLOSED",
            message=f"Paper position is already '{pos.status}'.",
        )

    exit_fill = apply_adverse_slippage(
        reference_price=exit_reference_price,
        is_entry_buy=False,
        bid=bid,
        ask=ask,
    )
    gross_pnl = ((exit_fill - pos.avg_entry_price) * Decimal(pos.qty)).quantize(_INR_QUANT)
    costs = compute_india_options_costs(
        entry_price=pos.avg_entry_price,
        exit_price=exit_fill,
        qty=pos.qty,
    )
    net_pnl = (gross_pnl - costs.total_cost_inr).quantize(_INR_QUANT)

    pos.exit_price = exit_fill
    pos.costs_inr = costs.total_cost_inr
    pos.realized_pnl_inr = net_pnl
    pos.status = close_status
    pos.closed_at = now_utc or datetime.now(UTC)

    await db.commit()
    await db.refresh(pos)
    return pos


async def auto_square_off_open_positions(
    db: AsyncSession,
    *,
    now_utc: datetime | None = None,
) -> int:
    """Enforce mandatory 15:15 IST intraday auto-square-off on all open paper positions."""
    now = now_utc or datetime.now(UTC)
    if to_ist(now).time() < _SQUARE_OFF_IST:
        return 0

    open_positions = (
        (await db.execute(select(PaperPosition).where(PaperPosition.status == "open")))
        .scalars()
        .all()
    )
    count = 0
    for pos in open_positions:
        await close_paper_position(
            db,
            user_id=pos.user_id,
            position_id=pos.id,
            exit_reference_price=pos.avg_entry_price,
            close_status="squared_off",
            now_utc=now,
        )
        count += 1
    return count


async def compute_paper_performance(db: AsyncSession, *, user_id: UUID) -> dict[str, Any]:
    profile = await get_or_create_risk_profile(db, user_id=user_id)
    positions = (
        (
            await db.execute(
                select(PaperPosition)
                .where(PaperPosition.user_id == user_id)
                .order_by(PaperPosition.opened_at)
            )
        )
        .scalars()
        .all()
    )

    open_pos = [p for p in positions if p.status == "open"]
    closed_pos = [p for p in positions if p.status != "open" and p.realized_pnl_inr is not None]

    total_realized = sum(
        (p.realized_pnl_inr or Decimal("0.00") for p in closed_pos), Decimal("0.00")
    ).quantize(_INR_QUANT)
    total_costs = sum(
        (p.costs_inr or Decimal("0.00") for p in closed_pos), Decimal("0.00")
    ).quantize(_INR_QUANT)
    wins = [p for p in closed_pos if (p.realized_pnl_inr or Decimal("0")) > Decimal("0")]
    win_rate = (
        ((Decimal(len(wins)) / Decimal(len(closed_pos))) * Decimal("100")).quantize(_INR_QUANT)
        if closed_pos
        else None
    )
    expectancy = (
        (total_realized / Decimal(len(closed_pos))).quantize(_INR_QUANT) if closed_pos else None
    )
    deployed = sum(
        (p.avg_entry_price * Decimal(p.qty) for p in open_pos), Decimal("0.00")
    ).quantize(_INR_QUANT)
    util_pct = (
        ((deployed / profile.allocated_capital_inr) * Decimal("100")).quantize(_INR_QUANT)
        if profile.allocated_capital_inr > Decimal("0")
        else Decimal("0.00")
    )

    return {
        "allocated_capital_inr": str(profile.allocated_capital_inr),
        "currently_deployed_inr": str(deployed),
        "capital_utilization_pct": str(util_pct),
        "open_positions": len(open_pos),
        "closed_trades": len(closed_pos),
        "realized_pnl_inr": str(total_realized),
        "total_costs_inr": str(total_costs),
        "win_rate_pct": str(win_rate) if win_rate is not None else None,
        "expectancy_inr": str(expectancy) if expectancy is not None else None,
        "manual_halt": profile.manual_halt,
    }
