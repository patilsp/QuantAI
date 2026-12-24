"""Phase 9 Risk Guardian & Paper Trading REST endpoints (PAPER SIMULATION ONLY)."""

from __future__ import annotations

from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.dependencies import (
    get_db_session,
    require_authenticated,
    require_role,
    verify_same_origin,
)
from quant_api.db.models import PaperOrder, PaperPosition, RiskProfile, User
from quant_api.errors import AppError
from quant_api.schemas.paper_trading import (
    PaperClosePositionRequest,
    PaperEntryRequest,
    PaperEntryResponse,
    PaperOrderView,
    PaperPerformanceResponse,
    PaperPositionListResponse,
    PaperPositionView,
    RiskProfileUpdateRequest,
    RiskProfileView,
)
from quant_api.services.paper_trading import (
    close_paper_position,
    compute_paper_performance,
    get_or_create_risk_profile,
    submit_paper_entry,
    update_risk_profile,
)
from quant_core.clock import MarketClock
from quant_core.enums import DataQuality, Role

router = APIRouter(tags=["paper-trading"])

_require_mutator = require_role(Role.OWNER_ADMIN, Role.TRADER)


def _to_profile_view(row: RiskProfile) -> RiskProfileView:
    return RiskProfileView(
        user_id=row.user_id,
        allocated_capital_inr=str(row.allocated_capital_inr),
        max_daily_loss_inr=str(row.max_daily_loss_inr),
        max_risk_per_trade_inr=str(row.max_risk_per_trade_inr),
        max_deployment_pct=str(row.max_deployment_pct),
        max_trades_per_day=row.max_trades_per_day,
        max_concurrent_positions=row.max_concurrent_positions,
        max_consecutive_losses=row.max_consecutive_losses,
        manual_halt=row.manual_halt,
        updated_at=row.updated_at,
    )


def _to_order_view(row: PaperOrder) -> PaperOrderView:
    return PaperOrderView(
        id=row.id,
        risk_eval_id=row.risk_eval_id,
        instrument=row.instrument,
        option_type=row.option_type,
        strike_price=str(row.strike_price),
        expiry_date=row.expiry_date,
        side=cast(Literal["BUY"], row.side),
        product_type=cast(Literal["INTRADAY"], row.product_type),
        order_action=row.order_action,
        qty=row.qty,
        fill_price=str(row.fill_price) if row.fill_price is not None else None,
        costs_inr=str(row.costs_inr) if row.costs_inr is not None else None,
        status=row.status,
        idempotency_key=row.idempotency_key,
        created_at=row.created_at,
        filled_at=row.filled_at,
    )


def _to_position_view(row: PaperPosition) -> PaperPositionView:
    return PaperPositionView(
        id=row.id,
        instrument=row.instrument,
        option_type=row.option_type,
        strike_price=str(row.strike_price),
        expiry_date=row.expiry_date,
        qty=row.qty,
        avg_entry_price=str(row.avg_entry_price),
        stop_loss_price=str(row.stop_loss_price) if row.stop_loss_price is not None else None,
        target_price=str(row.target_price) if row.target_price is not None else None,
        exit_price=str(row.exit_price) if row.exit_price is not None else None,
        costs_inr=str(row.costs_inr) if row.costs_inr is not None else None,
        realized_pnl_inr=str(row.realized_pnl_inr) if row.realized_pnl_inr is not None else None,
        status=row.status,
        opened_at=row.opened_at,
        closed_at=row.closed_at,
    )


@router.get("/risk/profile", response_model=RiskProfileView)
async def get_risk_profile(
    current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> RiskProfileView:
    profile = await get_or_create_risk_profile(db, user_id=current_user.id)
    return _to_profile_view(profile)


@router.patch(
    "/risk/profile",
    response_model=RiskProfileView,
    dependencies=[Depends(verify_same_origin)],
)
async def patch_risk_profile(
    payload: RiskProfileUpdateRequest,
    current_user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> RiskProfileView:
    profile = await update_risk_profile(
        db,
        user_id=current_user.id,
        updates=payload.model_dump(exclude_unset=True),
    )
    return _to_profile_view(profile)


@router.post(
    "/paper/entries",
    status_code=status.HTTP_201_CREATED,
    response_model=PaperEntryResponse,
    dependencies=[Depends(verify_same_origin)],
)
async def create_paper_entry(
    payload: PaperEntryRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> PaperEntryResponse:
    if not idempotency_key or not idempotency_key.strip():
        raise AppError(
            status_code=400,
            code="IDEMPOTENCY_KEY_REQUIRED",
            message="Idempotency-Key header is required for paper trade entries.",
        )

    clock: MarketClock = request.app.state.clock
    order_row, position_row, eval_row = await submit_paper_entry(
        db,
        user_id=current_user.id,
        idempotency_key=idempotency_key.strip(),
        instrument=payload.instrument,
        option_type=payload.option_type,
        strike_price=payload.strike_price,
        expiry_date=payload.expiry_date,
        qty=payload.qty,
        reference_price=payload.reference_price,
        bid=payload.bid,
        ask=payload.ask,
        stop_loss_price=payload.stop_loss_price,
        target_price=payload.target_price,
        data_quality=DataQuality(payload.data_quality),
        clock_skew_ms=payload.clock_skew_ms,
        contract_is_liquid=payload.contract_is_liquid,
        now_utc=clock.now_utc(),
    )
    return PaperEntryResponse(
        order=_to_order_view(order_row),
        position=_to_position_view(position_row) if position_row is not None else None,
        risk_eval_id=eval_row.id,
        risk_decision=eval_row.decision,
    )


@router.get("/paper/positions", response_model=PaperPositionListResponse)
async def list_paper_positions(
    current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> PaperPositionListResponse:
    rows = (
        (
            await db.execute(
                select(PaperPosition)
                .where(PaperPosition.user_id == current_user.id)
                .order_by(desc(PaperPosition.opened_at))
                .limit(100)
            )
        )
        .scalars()
        .all()
    )
    return PaperPositionListResponse(positions=[_to_position_view(r) for r in rows])


@router.post(
    "/paper/positions/{position_id}/close",
    response_model=PaperPositionView,
    dependencies=[Depends(verify_same_origin)],
)
async def close_position(
    position_id: UUID,
    payload: PaperClosePositionRequest,
    request: Request,
    current_user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> PaperPositionView:
    clock: MarketClock = request.app.state.clock
    pos = await close_paper_position(
        db,
        user_id=current_user.id,
        position_id=position_id,
        exit_reference_price=payload.exit_reference_price,
        bid=payload.bid,
        ask=payload.ask,
        now_utc=clock.now_utc(),
    )
    return _to_position_view(pos)


@router.get("/paper/performance", response_model=PaperPerformanceResponse)
async def get_paper_performance(
    current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> PaperPerformanceResponse:
    summary = await compute_paper_performance(db, user_id=current_user.id)
    return PaperPerformanceResponse(**summary)
