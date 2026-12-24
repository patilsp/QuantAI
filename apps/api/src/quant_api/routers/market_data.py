"""Phase 2 read-only market data and owner DhanHQ token vault endpoints."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.crypto import VaultCipher
from quant_api.auth.dependencies import (
    get_db_session,
    require_authenticated,
    require_role,
    verify_same_origin,
)
from quant_api.auth.sessions import record_audit_event
from quant_api.config import Settings
from quant_api.db.models import InstrumentMaster, MarketCandle, User
from quant_api.errors import AppError
from quant_api.schemas.market_data import (
    CandleItem,
    CandleListResponse,
    DhanSyncRequest,
    DhanSyncResponse,
    DhanTokenStatusResponse,
    DhanTokenStoreRequest,
    FeedStatusResponse,
    InstrumentListResponse,
    InstrumentSummary,
)
from quant_api.services.market_data import (
    get_feed_health_snapshot,
    get_latest_dhan_token_expiry,
    run_on_demand_dhan_sync,
    store_dhan_credentials,
)
from quant_core.clock import MarketClock, get_nse_session_phase
from quant_core.enums import Instrument, OptionType, Role

router = APIRouter(tags=["market-data"])

_require_owner = require_role(Role.OWNER_ADMIN)


@router.get("/market/feed/status", response_model=FeedStatusResponse)
async def feed_status(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
) -> FeedStatusResponse:
    """Return current DhanHQ feed health, DataQuality, and token expiry status (non-sensitive)."""
    clock: MarketClock = request.app.state.clock
    now_utc = clock.now_utc()

    f_status, quality, skew_ms, reconnects, last_event = await get_feed_health_snapshot(
        db=db, clock=clock
    )
    configured, expires_at = await get_latest_dhan_token_expiry(db)
    is_expired = bool(configured and expires_at is not None and now_utc >= expires_at)

    response.headers["X-Data-Quality"] = quality.value
    return FeedStatusResponse(
        feed_status=f_status,
        data_quality=quality,
        session_phase=get_nse_session_phase(now_utc),
        clock_skew_ms=skew_ms,
        reconnect_count=reconnects,
        last_event_utc=last_event,
        dhan_token_configured=configured,
        dhan_token_expires_at_utc=expires_at,
        dhan_token_expired=is_expired,
    )


@router.get("/market/instruments", response_model=InstrumentListResponse)
async def list_instruments(
    underlying: Instrument | None = Query(default=None),
    segment: Literal["IDX_I", "NSE_FNO"] | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    cursor: UUID | None = Query(default=None),
    _user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> InstrumentListResponse:
    """Cursor-paginated active NIFTY/BANKNIFTY/INDIAVIX instruments."""
    stmt = select(InstrumentMaster).order_by(InstrumentMaster.id.asc()).limit(limit + 1)
    if underlying is not None:
        stmt = stmt.where(InstrumentMaster.underlying == underlying.value)
    if segment is not None:
        stmt = stmt.where(InstrumentMaster.segment == segment)
    if cursor is not None:
        stmt = stmt.where(InstrumentMaster.id > cursor)

    rows = list((await db.execute(stmt)).scalars().all())
    next_cursor: str | None = None
    if len(rows) > limit:
        next_cursor = str(rows[limit - 1].id)
        rows = rows[:limit]

    return InstrumentListResponse(
        items=[
            InstrumentSummary(
                id=row.id,
                exchange=row.exchange,
                segment=row.segment,
                security_id=row.security_id,
                underlying=Instrument(row.underlying),
                instrument_type=row.instrument_type,
                trading_symbol=row.trading_symbol,
                expiry_date=row.expiry_date,
                strike_price=row.strike_price,
                option_type=OptionType(row.option_type) if row.option_type else None,
                lot_size=row.lot_size,
                tick_size=row.tick_size,
                valid_from=row.valid_from,
            )
            for row in rows
        ],
        next_cursor=next_cursor,
    )


@router.get("/market/candles", response_model=CandleListResponse)
async def list_candles(
    request: Request,
    response: Response,
    instrument_id: UUID = Query(...),
    timeframe: Literal["1m", "5m", "15m", "1d"] = Query(default="5m"),
    from_utc: datetime | None = Query(default=None),
    to_utc: datetime | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> CandleListResponse:
    """Query normalized candles with separate exchange/receive timestamps and X-Data-Quality."""
    clock: MarketClock = request.app.state.clock
    instrument = await db.get(InstrumentMaster, instrument_id)
    if instrument is None:
        raise AppError(
            code="INSTRUMENT_NOT_FOUND",
            message="Instrument not found in versioned instrument master.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    stmt = (
        select(MarketCandle)
        .where(
            MarketCandle.instrument_id == instrument_id,
            MarketCandle.timeframe == timeframe,
        )
        .order_by(MarketCandle.candle_exchange_ts.asc())
        .limit(limit)
    )
    if from_utc is not None:
        stmt = stmt.where(MarketCandle.candle_exchange_ts >= from_utc)
    if to_utc is not None:
        stmt = stmt.where(MarketCandle.candle_exchange_ts <= to_utc)

    bars = list((await db.execute(stmt)).scalars().all())
    _, quality, _, _, _ = await get_feed_health_snapshot(db=db, clock=clock)
    response.headers["X-Data-Quality"] = quality.value

    return CandleListResponse(
        instrument_id=instrument_id,
        timeframe=timeframe,
        data_quality=quality,
        items=[
            CandleItem(
                instrument_id=bar.instrument_id,
                timeframe=timeframe,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                volume=bar.volume,
                open_interest=bar.open_interest,
                candle_exchange_ts=bar.candle_exchange_ts,
                received_ts=bar.received_ts,
                source=bar.source,
                schema_version=bar.schema_version,
            )
            for bar in bars
        ],
    )


@router.post("/admin/dhan/token", response_model=DhanTokenStatusResponse)
async def upsert_dhan_token(
    payload: DhanTokenStoreRequest,
    request: Request,
    owner: User = Depends(_require_owner),
    db: AsyncSession = Depends(get_db_session),
) -> DhanTokenStatusResponse:
    """Encrypt and store owner's 24-hour DhanHQ v2 token in vault (never echoed back)."""
    verify_same_origin(request)
    settings: Settings = request.app.state.settings
    clock: MarketClock = request.app.state.clock
    request_id = str(getattr(request.state, "request_id", ""))

    cipher = VaultCipher(settings.quant_vault_master_key.get_secret_value())
    expires_at = await store_dhan_credentials(
        db=db,
        cipher=cipher,
        clock=clock,
        user_id=owner.id,
        client_id=payload.client_id.strip(),
        access_token=payload.access_token.strip(),
        ttl_hours=payload.ttl_hours,
    )
    await record_audit_event(
        db=db,
        clock=clock,
        event_type="admin.dhan_token_updated",
        actor_user_id=owner.id,
        request_id=request_id,
        payload={"provider": "dhanhq_v2", "ttl_hours": payload.ttl_hours},
        source="quant_api.market_data",
    )

    return DhanTokenStatusResponse(
        configured=True,
        expires_at_utc=expires_at,
        is_expired=False,
    )


@router.post("/admin/dhan/sync", response_model=DhanSyncResponse)
async def trigger_dhan_sync(
    payload: DhanSyncRequest,
    request: Request,
    owner: User = Depends(_require_owner),
    db: AsyncSession = Depends(get_db_session),
) -> DhanSyncResponse:
    """Owner-only on-demand read-only sync of DhanHQ scrip master and index candles."""
    verify_same_origin(request)
    settings: Settings = request.app.state.settings
    clock: MarketClock = request.app.state.clock
    request_id = str(getattr(request.state, "request_id", ""))

    cipher = VaultCipher(settings.quant_vault_master_key.get_secret_value())
    parsed, inserted, candles_synced, skipped_reason, synced_at = await run_on_demand_dhan_sync(
        db=db,
        cipher=cipher,
        clock=clock,
        user_id=owner.id,
        sync_instruments=payload.sync_instruments,
        sync_candles=payload.sync_candles,
        lookback_days=payload.lookback_days,
    )
    await record_audit_event(
        db=db,
        clock=clock,
        event_type="admin.dhan_sync_triggered",
        actor_user_id=owner.id,
        request_id=request_id,
        payload={
            "instruments_parsed": parsed,
            "instruments_inserted": inserted,
            "candles_synced": candles_synced,
            "candles_skipped_reason": skipped_reason,
        },
        source="quant_api.market_data",
    )

    return DhanSyncResponse(
        instruments_parsed=parsed,
        instruments_inserted=inserted,
        candles_synced=candles_synced,
        candles_skipped_reason=skipped_reason,
        synced_at_utc=synced_at,
    )
