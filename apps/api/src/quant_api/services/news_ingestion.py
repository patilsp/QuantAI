"""Idempotent news ingestion service with deduplication and bounded AI summarization."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.db.models import NewsItem, NewsSource
from quant_api.logging import get_logger
from quant_api.news.adapters import OfficialRssAdapter, RawNewsEntry
from quant_api.news.classifier import (
    DisabledNewsSummarizer,
    NewsSummarizerProtocol,
    classify_news_item,
    compute_news_dedupe_key,
)
from quant_core.clock import MarketClock

logger = get_logger(__name__)


async def ingest_entries_for_source(
    *,
    db: AsyncSession,
    clock: MarketClock,
    source: NewsSource,
    entries: list[RawNewsEntry],
    summarizer: NewsSummarizerProtocol | None = None,
) -> tuple[int, int]:
    """Ingest raw entries idempotently. Returns (inserted_count, deduplicated_count)."""
    active_summarizer: NewsSummarizerProtocol = summarizer or DisabledNewsSummarizer()
    inserted = 0
    deduplicated = 0

    for entry in entries:
        dedupe_key = compute_news_dedupe_key(entry.title, entry.source_url)
        existing = (
            await db.execute(select(NewsItem).where(NewsItem.dedupe_key == dedupe_key))
        ).scalar_one_or_none()
        if existing is not None:
            existing.corroboration_count += 1
            if existing.verification_status == "unverified" and existing.corroboration_count >= 2:
                existing.verification_status = "corroborated"
            deduplicated += 1
            continue

        classification = classify_news_item(
            title=entry.title,
            snippet=entry.snippet,
            source_tier=source.source_tier,
        )

        ai_summary_text: str | None = None
        ai_model: str | None = None
        try:
            summary_obj, model_name = await active_summarizer.summarize(
                title=entry.title,
                snippet=entry.snippet,
            )
            if summary_obj is not None:
                ai_summary_text = (
                    f"{summary_obj.summary} "
                    f"(Impact: {summary_obj.impact_rationale} | "
                    f"Note: {summary_obj.uncertainty_note})"
                )
                ai_model = model_name
        except Exception as exc:  # noqa: BLE001
            logger.warning("news_summarizer_failed", error_type=type(exc).__name__)

        db.add(
            NewsItem(
                source_id=source.id,
                dedupe_key=dedupe_key,
                title=entry.title,
                source_url=entry.source_url,
                raw_payload_json=dict(entry.raw_payload),
                published_ts=entry.published_ts,
                received_ts=clock.now_utc(),
                instruments_json=classification.instruments,
                category=classification.category,
                impact_level=classification.impact_level,
                verification_status=classification.verification_status,
                corroboration_count=1,
                ai_summary=ai_summary_text,
                ai_model=ai_model,
                schema_version=1,
            )
        )
        inserted += 1

    await db.flush()
    return inserted, deduplicated


_DEFAULT_OFFICIAL_NEWS_SOURCES: tuple[tuple[str, str, str], ...] = (
    ("RBI Press Releases", "official", "https://rbi.org.in/pressreleases_rss.xml"),
    ("SEBI Latest Updates", "official", "https://www.sebi.gov.in/sebirss.xml"),
)


async def sync_enabled_news_sources(
    *,
    db: AsyncSession,
    clock: MarketClock,
    adapter: OfficialRssAdapter | None = None,
) -> tuple[int, int, int, list[str], datetime]:
    """Poll all enabled news sources (seeding default RBI/SEBI official feeds if empty)."""
    now_utc = clock.now_utc()
    sources = list(
        (await db.execute(select(NewsSource).where(NewsSource.enabled.is_(True)))).scalars().all()
    )
    if not sources:
        any_existing = (await db.execute(select(NewsSource).limit(1))).scalar_one_or_none()
        if any_existing is None:
            for name, tier, url in _DEFAULT_OFFICIAL_NEWS_SOURCES:
                src = NewsSource(
                    name=name,
                    source_tier=tier,
                    base_url=url,
                    enabled=True,
                    poll_interval_sec=300,
                    created_at=now_utc,
                    updated_at=now_utc,
                )
                db.add(src)
                sources.append(src)
            await db.flush()

    rss_adapter = adapter or OfficialRssAdapter()
    sources_polled = 0
    total_inserted = 0
    total_deduped = 0
    failed_sources: list[str] = []

    for source in sources:
        sources_polled += 1
        try:
            entries = await rss_adapter.fetch(source.base_url)
            inserted, deduped = await ingest_entries_for_source(
                db=db, clock=clock, source=source, entries=entries
            )
            total_inserted += inserted
            total_deduped += deduped
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "news_source_sync_failed",
                source=source.name,
                error_type=type(exc).__name__,
            )
            failed_sources.append(source.name)

    return sources_polled, total_inserted, total_deduped, failed_sources, now_utc
