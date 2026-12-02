"""Standalone Phase 9 Paper Engine worker (15:15 IST intraday auto-square-off)."""

from __future__ import annotations

import asyncio
import logging
import os

from quant_api.config import get_settings
from quant_api.db.session import DatabaseManager
from quant_api.services.paper_trading import auto_square_off_open_positions

logger = logging.getLogger("quant.worker.paper_engine")


async def run_worker_loop(
    *, poll_interval_seconds: float = 15.0, max_cycles: int | None = None
) -> None:
    settings = get_settings()
    db_manager = DatabaseManager(settings.database_url)
    cycles = 0
    try:
        while max_cycles is None or cycles < max_cycles:
            async for session in db_manager.session():
                squared = await auto_square_off_open_positions(session)
                if squared:
                    logger.info("Auto-squared off %d open paper position(s) at 15:15 IST.", squared)
            cycles += 1
            if max_cycles is None or cycles < max_cycles:
                await asyncio.sleep(poll_interval_seconds)
    finally:
        await db_manager.dispose()


def main() -> None:
    logging.basicConfig(level=os.getenv("QUANT_LOG_LEVEL", "INFO"))
    poll_interval = float(os.getenv("QUANT_PAPER_WORKER_POLL_SECONDS", "15.0"))
    asyncio.run(run_worker_loop(poll_interval_seconds=poll_interval))


if __name__ == "__main__":
    main()
