"""Phase 7 Options Intelligence REST endpoints (NIFTY & BANKNIFTY, CE/PE BUY only)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal, cast

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.dependencies import get_db_session, require_authenticated
from quant_api.db.models import User
from quant_api.errors import AppError
from quant_api.schemas.options import (
    BuyCandidatesResponse,
    BuyCandidateView,
    ExpiryListResponse,
    ExpiryRiskView,
    OptionChainResponse,
    OptionContractQuoteView,
    OptionTypeLiteral,
    UnderlyingLiteral,
)
from quant_api.services.options import (
    get_buy_contract_candidates,
    get_latest_chain_with_analytics,
    list_active_expiries,
)

router = APIRouter(prefix="/options", tags=["options"])


def _validate_underlying(raw: str) -> UnderlyingLiteral:
    normalized = raw.strip().upper()
    if normalized not in ("NIFTY", "BANKNIFTY"):
        raise AppError(
            status_code=400,
            code="UNSUPPORTED_INSTRUMENT",
            message=(
                f"Instrument '{raw}' is not supported for options intelligence. "
                "Only NIFTY and BANKNIFTY are permitted."
            ),
        )
    return cast(UnderlyingLiteral, normalized)


def _dec_str(val: Decimal | None) -> str | None:
    return str(val) if val is not None else None


@router.get("/{underlying}/expiries", response_model=ExpiryListResponse)
async def get_option_expiries(
    underlying: str,
    _current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> ExpiryListResponse:
    sym = _validate_underlying(underlying)
    expiries = await list_active_expiries(db, underlying=sym)
    return ExpiryListResponse(underlying=sym, expiries=expiries)


@router.get("/{underlying}/chain", response_model=OptionChainResponse)
async def get_option_chain(
    underlying: str,
    response: Response,
    expiry: date | None = Query(default=None),
    _current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> OptionChainResponse:
    sym = _validate_underlying(underlying)
    snapshot, quotes, summary, risk = await get_latest_chain_with_analytics(
        db, underlying=sym, expiry_date=expiry
    )
    if snapshot is None:
        response.headers["X-Data-Quality"] = "unavailable"
        return OptionChainResponse(
            underlying=sym,
            expiry_date=expiry,
            spot_price=None,
            snapshot_exchange_ts=None,
            received_ts=None,
            atm_strike=None,
            atm_straddle_price=None,
            implied_move_pct=None,
            pcr_oi=None,
            pcr_volume=None,
            max_pain_strike=None,
            call_oi_wall=None,
            put_oi_wall=None,
            data_quality="unavailable",
            expiry_risk=None,
            quotes=[],
        )

    response.headers["X-Data-Quality"] = snapshot.data_quality
    return OptionChainResponse(
        underlying=sym,
        expiry_date=snapshot.expiry_date,
        spot_price=_dec_str(snapshot.spot_price),
        snapshot_exchange_ts=snapshot.snapshot_exchange_ts,
        received_ts=snapshot.received_ts,
        atm_strike=_dec_str(snapshot.atm_strike),
        atm_straddle_price=_dec_str(snapshot.atm_straddle_price),
        implied_move_pct=_dec_str(summary.implied_move_pct) if summary else None,
        pcr_oi=_dec_str(snapshot.pcr_oi),
        pcr_volume=_dec_str(snapshot.pcr_volume),
        max_pain_strike=_dec_str(snapshot.max_pain_strike),
        call_oi_wall=_dec_str(summary.call_oi_wall) if summary else None,
        put_oi_wall=_dec_str(summary.put_oi_wall) if summary else None,
        data_quality=snapshot.data_quality,
        expiry_risk=(
            ExpiryRiskView(
                is_expiry_day=risk.is_expiry_day,
                days_to_expiry=risk.days_to_expiry,
                is_past_square_off_cutoff=risk.is_past_square_off_cutoff,
                gamma_risk_elevated=risk.gamma_risk_elevated,
                note=risk.note,
            )
            if risk
            else None
        ),
        quotes=[
            OptionContractQuoteView(
                strike_price=str(q.strike_price),
                option_type=cast(OptionTypeLiteral, q.option_type),
                ltp=_dec_str(q.ltp),
                bid=_dec_str(q.bid),
                ask=_dec_str(q.ask),
                spread_pct=_dec_str(q.spread_pct),
                volume=q.volume,
                oi=q.oi,
                oi_change=q.oi_change,
                iv=_dec_str(q.iv),
                delta=_dec_str(q.delta),
                gamma=_dec_str(q.gamma),
                theta=_dec_str(q.theta),
                vega=_dec_str(q.vega),
                is_liquid=q.is_liquid,
            )
            for q in quotes
        ],
    )


@router.get("/{underlying}/candidates", response_model=BuyCandidatesResponse)
async def get_option_buy_candidates(
    underlying: str,
    response: Response,
    option_type: Literal["CE", "PE"] = Query(default="CE"),
    expiry: date | None = Query(default=None),
    limit: int = Query(default=5, ge=1, le=15),
    _current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> BuyCandidatesResponse:
    sym = _validate_underlying(underlying)
    snapshot, candidates = await get_buy_contract_candidates(
        db,
        underlying=sym,
        option_type=option_type,
        expiry_date=expiry,
        limit=limit,
    )
    if snapshot is None:
        response.headers["X-Data-Quality"] = "unavailable"
        return BuyCandidatesResponse(
            underlying=sym,
            option_type=option_type,
            expiry_date=expiry,
            spot_price=None,
            data_quality="unavailable",
            candidates=[],
        )

    response.headers["X-Data-Quality"] = snapshot.data_quality
    return BuyCandidatesResponse(
        underlying=sym,
        option_type=option_type,
        expiry_date=snapshot.expiry_date,
        spot_price=_dec_str(snapshot.spot_price),
        data_quality=snapshot.data_quality,
        candidates=[
            BuyCandidateView(
                strike_price=str(c.strike_price),
                option_type=c.option_type,
                moneyness_bucket=c.moneyness_bucket,
                ltp=str(c.ltp),
                spread_pct=str(c.spread_pct),
                oi=c.oi,
                volume=c.volume,
                iv=_dec_str(c.iv),
                delta=_dec_str(c.delta),
                score=str(c.score),
            )
            for c in candidates
        ],
    )
