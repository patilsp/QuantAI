"""Standalone DhanHQ v2 Market Data Worker (ADR-001).

Runs independently of `apps/api`:
1. Syncs versioned NIFTY / BANKNIFTY / INDIAVIX instrument master from DhanHQ CSV.
2. Archives raw payloads verbatim to partitioned Parquet (`data/raw/dhanhq/`).
3. Streams live binary WebSocket ticks with token redaction and exponential backoff.
4. Publishes FeedStatus and DataQuality updates.
"""

import argparse
import asyncio
import json
from pathlib import Path

import websockets
from sqlalchemy import select

from broker_dhan.auth import redact_dhan_url
from broker_dhan.instrument_master import (
    fetch_dhan_scrip_master_csv,
    parse_dhan_scrip_master_csv,
)
from broker_dhan.websocket_feed import (
    build_subscription_frames,
    build_ws_url,
    parse_binary_packet,
)
from quant_api.auth.crypto import VaultCipher
from quant_api.config import get_settings
from quant_api.db.models import FeedHealthEvent, User
from quant_api.db.session import create_db_manager
from quant_api.logging import configure_logging, get_logger
from quant_api.services.market_data import load_dhan_credentials, sync_instruments_to_db
from quant_api.services.raw_parquet import RawMarketRecord, write_raw_records_parquet
from quant_core.clock import SystemClock, to_ist
from quant_core.enums import DataQuality, FeedStatus

logger = get_logger("workers.market_data")


async def run_worker(*, check_only: bool = False) -> None:
    settings = get_settings()
    configure_logging(log_level=settings.quant_log_level, log_format=settings.quant_log_format)
    clock = SystemClock()
    db_manager = create_db_manager(settings)
    cipher = VaultCipher(settings.quant_vault_master_key.get_secret_value())
    raw_dir = Path("data/raw")

    logger.info("market_data_worker_starting", check_only=check_only)

    try:
        async for session in db_manager.session():
            owner = (
                await session.execute(select(User).where(User.role == "owner_admin").limit(1))
            ).scalar_one_or_none()
            if owner is None:
                logger.warning("no_owner_account_provisioned_yet")
                return

            creds = await load_dhan_credentials(db=session, cipher=cipher, user_id=owner.id)
            if creds is None or creds.is_expired(clock.now_utc()):
                session.add(
                    FeedHealthEvent(
                        feed_status=FeedStatus.DISCONNECTED.value,
                        data_quality=DataQuality.UNKNOWN.value,
                        details_json={"reason": "dhan_token_missing_or_expired"},
                        occurred_at=clock.now_utc(),
                    )
                )
                await session.commit()
                logger.warning("dhan_token_missing_or_expired")
                return

            if check_only:
                logger.info(
                    "market_data_worker_preflight_ok",
                    owner_email=owner.email,
                    token_expires_at_utc=(
                        creds.expires_at_utc.isoformat() if creds.expires_at_utc else None
                    ),
                )
                return

            # 1. Pre-market instrument master sync
            csv_text = await fetch_dhan_scrip_master_csv()
            write_raw_records_parquet(
                [
                    RawMarketRecord(
                        received_ts=clock.now_utc(),
                        payload_type="scrip_master_csv",
                        raw_bytes=csv_text.encode("utf-8"),
                    )
                ],
                base_dir=raw_dir,
            )
            parsed = parse_dhan_scrip_master_csv(csv_text)
            today_ist = to_ist(clock.now_utc()).date()
            inserted = await sync_instruments_to_db(
                db=session, instruments=parsed, valid_from=today_ist
            )
            await session.commit()
            logger.info("instrument_master_synced", parsed=len(parsed), inserted=inserted)

            # 2. Live WebSocket stream with exponential backoff and health heartbeats
            ws_url = build_ws_url(creds)
            safe_url = redact_dhan_url(ws_url)
            index_targets = [(i.segment, i.security_id) for i in parsed if i.segment == "IDX_I"]
            frames = build_subscription_frames(index_targets, request_code=15)

            reconnect_count = 0
            while True:
                try:
                    logger.info("dhan_ws_connecting", url=safe_url, reconnect_count=reconnect_count)
                    async with websockets.connect(ws_url, ping_interval=20, ping_timeout=10) as ws:
                        for frame in frames:
                            await ws.send(json.dumps(frame))
                        session.add(
                            FeedHealthEvent(
                                feed_status=FeedStatus.CONNECTED.value,
                                data_quality=DataQuality.VALID.value,
                                clock_skew_ms=0,
                                reconnect_count=reconnect_count,
                                details_json={
                                    "mode": "local_ws_worker",
                                    "subscribed_targets": len(index_targets),
                                },
                                occurred_at=clock.now_utc(),
                            )
                        )
                        await session.commit()

                        buffer: list[RawMarketRecord] = []
                        async for message in ws:
                            if isinstance(message, bytes):
                                rx_ts = clock.now_utc()
                                buffer.append(
                                    RawMarketRecord(
                                        received_ts=rx_ts,
                                        payload_type="ws_binary_tick",
                                        raw_bytes=message,
                                    )
                                )
                                parse_binary_packet(message, rx_ts)
                                if len(buffer) >= 50:
                                    write_raw_records_parquet(buffer, base_dir=raw_dir)
                                    buffer.clear()
                                    session.add(
                                        FeedHealthEvent(
                                            feed_status=FeedStatus.CONNECTED.value,
                                            data_quality=DataQuality.VALID.value,
                                            clock_skew_ms=0,
                                            reconnect_count=reconnect_count,
                                            details_json={"mode": "local_ws_worker"},
                                            occurred_at=rx_ts,
                                        )
                                    )
                                    await session.commit()
                except Exception as exc:  # noqa: BLE001
                    reconnect_count += 1
                    backoff = min(60, 2 ** min(reconnect_count, 6))
                    session.add(
                        FeedHealthEvent(
                            feed_status=FeedStatus.DISCONNECTED.value,
                            data_quality=DataQuality.STALE.value,
                            reconnect_count=reconnect_count,
                            details_json={
                                "mode": "local_ws_worker",
                                "error_type": type(exc).__name__,
                            },
                            occurred_at=clock.now_utc(),
                        )
                    )
                    await session.commit()
                    logger.warning(
                        "dhan_ws_disconnected",
                        error_type=type(exc).__name__,
                        reconnect_in_sec=backoff,
                    )
                    await asyncio.sleep(backoff)
    finally:
        await db_manager.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Quant AI DhanHQ v2 Market Data WebSocket Worker.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify DB connectivity, owner account, and DhanHQ vault token without streaming.",
    )
    args = parser.parse_args()
    asyncio.run(run_worker(check_only=args.check))


if __name__ == "__main__":
    main()
