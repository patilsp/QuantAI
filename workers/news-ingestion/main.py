"""Standalone News Ingestion Worker (ADR-001).

Polls enabled official/tier1 news_sources on schedule, isolating per-source
failures and deduplicating items idempotently into PostgreSQL.
"""

import asyncio

from quant_core.clock import SystemClock
from sqlalchemy import select

from quant_api.config import get_settings
from quant_api.db.models import NewsSource
from quant_api.db.session import create_db_manager
from quant_api.logging import configure_logging, get_logger
from quant_api.news.adapters import OfficialRssAdapter
from quant_api.services.news_ingestion import ingest_entries_for_source

logger = get_logger("workers.news_ingestion")


async def poll_once() -> None:
    settings = get_settings()
    clock = SystemClock()
    db_manager = create_db_manager(settings)
    adapter = OfficialRssAdapter()

    try:
        async for session in db_manager.session():
            sources = list(
                (
                    await session.execute(
                        select(NewsSource).where(NewsSource.enabled.is_(True))
                    )
                )
                .scalars()
                .all()
            )
            for source in sources:
                try:
                    entries = await adapter.fetch(source.base_url)
                    inserted, deduped = await ingest_entries_for_source(
                        db=session,
                        clock=clock,
                        source=source,
                        entries=entries,
                    )
                    await session.commit()
                    logger.info(
                        "news_source_polled",
                        source=source.name,
                        inserted=inserted,
                        deduplicated=deduped,
                    )
                except Exception as exc:  # noqa: BLE001
                    await session.rollback()
                    logger.warning(
                        "news_source_poll_failed",
                        source=source.name,
                        error_type=type(exc).__name__,
                    )
    finally:
        await db_manager.dispose()


async def main() -> None:
    settings = get_settings()
    configure_logging(log_level=settings.quant_log_level, log_format=settings.quant_log_format)
    logger.info("news_ingestion_worker_starting")
    while True:
        await poll_once()
        await asyncio.sleep(300)


if __name__ == "__main__":
    asyncio.run(main())
