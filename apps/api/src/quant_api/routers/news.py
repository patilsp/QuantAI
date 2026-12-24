"""Phase 4 News Intelligence REST endpoints."""

from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.dependencies import (
    get_db_session,
    require_authenticated,
    require_role,
    verify_same_origin,
)
from quant_api.auth.sessions import record_audit_event
from quant_api.db.models import NewsItem, NewsSource, User
from quant_api.errors import AppError
from quant_api.schemas.news import (
    NewsItemListResponse,
    NewsItemSummary,
    NewsSourceListResponse,
    NewsSourceSummary,
    NewsSourceUpdateRequest,
    NewsSyncResponse,
)
from quant_api.services.news_ingestion import sync_enabled_news_sources
from quant_core.clock import MarketClock
from quant_core.enums import Instrument, Role

router = APIRouter(tags=["news"])

_require_owner = require_role(Role.OWNER_ADMIN)


def _to_item_summary(item: NewsItem, source: NewsSource) -> NewsItemSummary:
    return NewsItemSummary(
        id=item.id,
        source_id=item.source_id,
        source_name=source.name,
        source_tier=cast(Literal["official", "tier1_wire", "secondary"], source.source_tier),
        title=item.title,
        source_url=item.source_url,
        published_ts=item.published_ts,
        received_ts=item.received_ts,
        instruments=list(item.instruments_json),
        category=item.category,
        impact_level=cast(Literal["high", "medium", "low", "unknown"], item.impact_level),
        verification_status=cast(
            Literal["verified_official", "corroborated", "unverified"],
            item.verification_status,
        ),
        corroboration_count=item.corroboration_count,
        ai_summary=item.ai_summary,
        ai_model=item.ai_model,
    )


@router.get("/news", response_model=NewsItemListResponse)
async def list_news(
    instrument: Instrument | None = Query(default=None),
    impact_level: Literal["high", "medium", "low", "unknown"] | None = Query(default=None),
    source_tier: Literal["official", "tier1_wire", "secondary"] | None = Query(default=None),
    verification_status: Literal["verified_official", "corroborated", "unverified"] | None = Query(
        default=None
    ),
    limit: int = Query(default=30, ge=1, le=200),
    cursor: UUID | None = Query(default=None),
    _user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> NewsItemListResponse:
    """Cursor-paginated, filterable financial news feed."""
    stmt = (
        select(NewsItem, NewsSource)
        .join(NewsSource, NewsSource.id == NewsItem.source_id)
        .order_by(NewsItem.id.desc())
    )
    if impact_level is not None:
        stmt = stmt.where(NewsItem.impact_level == impact_level)
    if source_tier is not None:
        stmt = stmt.where(NewsSource.source_tier == source_tier)
    if verification_status is not None:
        stmt = stmt.where(NewsItem.verification_status == verification_status)
    if cursor is not None:
        stmt = stmt.where(NewsItem.id < cursor)

    rows = list((await db.execute(stmt.limit(limit * 2 + 1))).all())
    filtered: list[tuple[NewsItem, NewsSource]] = []
    for item_row, src_row in rows:
        if instrument is not None and instrument.value not in (item_row.instruments_json or []):
            continue
        filtered.append((item_row, src_row))
        if len(filtered) > limit:
            break

    next_cursor: str | None = None
    if len(filtered) > limit:
        next_cursor = str(filtered[limit - 1][0].id)
        filtered = filtered[:limit]

    return NewsItemListResponse(
        items=[_to_item_summary(i, s) for i, s in filtered],
        next_cursor=next_cursor,
    )


@router.get("/news/sources", response_model=NewsSourceListResponse)
async def list_news_sources(
    _user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> NewsSourceListResponse:
    """List configured news sources and trust tiers."""
    sources = list(
        (await db.execute(select(NewsSource).order_by(NewsSource.name.asc()))).scalars().all()
    )
    return NewsSourceListResponse(
        items=[
            NewsSourceSummary(
                id=s.id,
                name=s.name,
                source_tier=cast(Literal["official", "tier1_wire", "secondary"], s.source_tier),
                base_url=s.base_url,
                enabled=s.enabled,
                poll_interval_sec=s.poll_interval_sec,
            )
            for s in sources
        ]
    )


@router.get("/news/{news_id}", response_model=NewsItemSummary)
async def get_news_item(
    news_id: UUID,
    _user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> NewsItemSummary:
    """Inspect a single news item with full provenance."""
    row = (
        await db.execute(
            select(NewsItem, NewsSource)
            .join(NewsSource, NewsSource.id == NewsItem.source_id)
            .where(NewsItem.id == news_id)
        )
    ).first()
    if row is None:
        raise AppError(
            code="NEWS_NOT_FOUND",
            message="News item not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return _to_item_summary(row[0], row[1])


@router.patch("/admin/news/sources/{source_id}", response_model=NewsSourceSummary)
async def update_news_source(
    source_id: UUID,
    payload: NewsSourceUpdateRequest,
    request: Request,
    owner: User = Depends(_require_owner),
    db: AsyncSession = Depends(get_db_session),
) -> NewsSourceSummary:
    """Enable/disable or tune poll interval of an approved news source (owner_admin only)."""
    verify_same_origin(request)
    clock: MarketClock = request.app.state.clock
    request_id = str(getattr(request.state, "request_id", ""))

    source = await db.get(NewsSource, source_id)
    if source is None:
        raise AppError(
            code="NEWS_SOURCE_NOT_FOUND",
            message="News source not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    changes: dict[str, object] = {}
    if payload.enabled is not None:
        source.enabled = payload.enabled
        changes["enabled"] = source.enabled
    if payload.poll_interval_sec is not None:
        source.poll_interval_sec = payload.poll_interval_sec
        changes["poll_interval_sec"] = source.poll_interval_sec
    source.updated_at = clock.now_utc()
    await db.flush()

    await record_audit_event(
        db=db,
        clock=clock,
        event_type="admin.news_source_updated",
        actor_user_id=owner.id,
        request_id=request_id,
        payload={"source_id": str(source.id), "changes": changes},
        source="quant_api.news",
    )

    return NewsSourceSummary(
        id=source.id,
        name=source.name,
        source_tier=cast(Literal["official", "tier1_wire", "secondary"], source.source_tier),
        base_url=source.base_url,
        enabled=source.enabled,
        poll_interval_sec=source.poll_interval_sec,
    )


@router.post("/admin/news/sync", response_model=NewsSyncResponse)
async def trigger_news_sync(
    request: Request,
    owner: User = Depends(_require_owner),
    db: AsyncSession = Depends(get_db_session),
) -> NewsSyncResponse:
    """Owner-only on-demand poll of enabled official RSS/Atom news feeds."""
    verify_same_origin(request)
    clock: MarketClock = request.app.state.clock
    request_id = str(getattr(request.state, "request_id", ""))

    polled, inserted, deduped, failed, synced_at = await sync_enabled_news_sources(
        db=db, clock=clock
    )
    await record_audit_event(
        db=db,
        clock=clock,
        event_type="admin.news_sync_triggered",
        actor_user_id=owner.id,
        request_id=request_id,
        payload={
            "sources_polled": polled,
            "items_inserted": inserted,
            "items_deduplicated": deduped,
            "failed_sources": failed,
        },
        source="quant_api.news",
    )

    return NewsSyncResponse(
        sources_polled=polled,
        items_inserted=inserted,
        items_deduplicated=deduped,
        failed_sources=failed,
        synced_at_utc=synced_at,
    )
