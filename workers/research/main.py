"""Standalone Phase 8 Quantitative Research experiment execution worker."""

from __future__ import annotations

import asyncio
import logging
import os

from quant_api.config import get_settings
from quant_api.db.session import DatabaseManager
from quant_api.services.research import process_queued_experiments

logger = logging.getLogger("quant.worker.research")


async def run_worker_loop(
    *, poll_interval_seconds: float = 5.0, max_cycles: int | None = None
) -> None:
    settings = get_settings()
    db_manager = DatabaseManager(settings.database_url)
    cycles = 0
    try:
        while max_cycles is None or cycles < max_cycles:
            async for session in db_manager.session():
                processed = await process_queued_experiments(session, limit=5)
                if processed:
                    logger.info("Processed %d queued research experiment(s).", processed)
            cycles += 1
            if max_cycles is None or cycles < max_cycles:
                await asyncio.sleep(poll_interval_seconds)
    finally:
        await db_manager.dispose()


def main() -> None:
    logging.basicConfig(level=os.getenv("QUANT_LOG_LEVEL", "INFO"))
    poll_interval = float(os.getenv("QUANT_RESEARCH_WORKER_POLL_SECONDS", "5.0"))
    asyncio.run(run_worker_loop(poll_interval_seconds=poll_interval))


if __name__ == "__main__":
    main()
