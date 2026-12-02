"""Phase 3 read-only Market Intelligence endpoints for NIFTY, BANKNIFTY, and INDIAVIX."""

from fastapi import APIRouter, Depends, Request, Response, status
from quant_core.clock import MarketClock
from quant_core.instruments import UnsupportedInstrumentError, validate_tradeable_instrument
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.dependencies import get_db_session, require_authenticated
from quant_api.db.models import User
from quant_api.errors import AppError
from quant_api.schemas.intelligence import (
    InstrumentIntelligenceResponse,
    MarketOverviewResponse,
    VixContextResponse,
)
from quant_api.services.market_intelligence import (
    compute_instrument_intelligence,
    compute_market_overview,
    compute_vix_context,
)

router = APIRouter(prefix="/intelligence", tags=["market-intelligence"])


@router.get("/overview", response_model=MarketOverviewResponse)
async def intelligence_overview(
    request: Request,
    response: Response,
    _user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> MarketOverviewResponse:
    """Combined NIFTY, BANKNIFTY, and INDIAVIX intelligence snapshot."""
    clock: MarketClock = request.app.state.clock
    overview = await compute_market_overview(db=db, clock=clock)
    response.headers["X-Data-Quality"] = overview.data_quality.value
    return overview


@router.get("/vix", response_model=VixContextResponse)
async def intelligence_vix(
    request: Request,
    response: Response,
    _user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> VixContextResponse:
    """Context-only INDIAVIX volatility regime snapshot."""
    clock: MarketClock = request.app.state.clock
    vix = await compute_vix_context(db=db, clock=clock)
    response.headers["X-Data-Quality"] = vix.data_quality.value
    return vix


@router.get("/{instrument}", response_model=InstrumentIntelligenceResponse)
async def intelligence_by_instrument(
    instrument: str,
    request: Request,
    response: Response,
    _user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> InstrumentIntelligenceResponse:
    """Intraday intelligence for NIFTY or BANKNIFTY (strictly allowlisted)."""
    try:
        validated = validate_tradeable_instrument(instrument)
    except UnsupportedInstrumentError as exc:
        raise AppError(
            code=exc.code,
            message=str(exc),
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    clock: MarketClock = request.app.state.clock
    result = await compute_instrument_intelligence(
        db=db, clock=clock, underlying=validated
    )
    response.headers["X-Data-Quality"] = result.data_quality.value
    return result
