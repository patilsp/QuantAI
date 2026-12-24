"""Standalone Deterministic Smart Alert Engine Worker (ADR-001, ADR-017, ADR-018)."""

import asyncio

from sqlalchemy import select

from quant_api.auth.crypto import VaultCipher
from quant_api.config import get_settings
from quant_api.db.models import AlertDelivery, AlertEvent, AlertRule, NewsItem
from quant_api.db.session import create_db_manager
from quant_api.logging import configure_logging, get_logger
from quant_api.services.alerts import (
    evaluate_and_record_alert,
    load_telegram_credentials,
    send_telegram_message,
)
from quant_api.services.market_intelligence import compute_market_overview
from quant_core.alerts import AlertContext
from quant_core.clock import SystemClock

logger = get_logger("workers.alert_engine")


async def evaluate_cycle() -> None:
    settings = get_settings()
    clock = SystemClock()
    db_manager = create_db_manager(settings)
    cipher = VaultCipher(settings.quant_vault_master_key.get_secret_value())

    try:
        async for session in db_manager.session():
            overview = await compute_market_overview(db=session, clock=clock)
            latest_news = (
                await session.execute(
                    select(NewsItem).order_by(NewsItem.received_ts.desc()).limit(1)
                )
            ).scalar_one_or_none()
            rules = list(
                (await session.execute(select(AlertRule).where(AlertRule.enabled.is_(True))))
                .scalars()
                .all()
            )

            for rule in rules:
                target = overview.nifty if rule.instrument == "NIFTY" else overview.banknifty
                ctx = AlertContext(
                    data_quality=overview.data_quality,
                    spot_price=target.spot_close,
                    session_vwap=target.session_vwap,
                    or_15m_state=target.or_15m_state,
                    vix_spot=overview.indiavix.spot_close,
                    news_impact_level=latest_news.impact_level if latest_news else None,
                )
                await evaluate_and_record_alert(
                    db=session,
                    clock=clock,
                    rule=rule,
                    context=ctx,
                    snapshot={
                        "instrument": rule.instrument,
                        "data_quality": overview.data_quality.value,
                    },
                )

            # Dispatch pending Telegram deliveries
            pending = list(
                (
                    await session.execute(
                        select(AlertDelivery, AlertEvent)
                        .join(AlertEvent, AlertEvent.id == AlertDelivery.event_id)
                        .where(
                            AlertDelivery.channel == "telegram",
                            AlertDelivery.delivery_status == "pending",
                        )
                    )
                ).all()
            )
            for delivery, event in pending:
                creds = await load_telegram_credentials(
                    db=session, cipher=cipher, user_id=event.user_id
                )
                if creds is None:
                    delivery.delivery_status = "failed"
                    delivery.last_error = "telegram_not_configured"
                    continue
                ok, err = await send_telegram_message(
                    bot_token=creds[0],
                    chat_id=creds[1],
                    text=f"[Quant AI | {event.severity.upper()}] {event.title}",
                )
                delivery.attempts += 1
                delivery.delivery_status = "sent" if ok else "failed"
                delivery.last_error = err
                if ok:
                    delivery.sent_at = clock.now_utc()

            await session.commit()
    finally:
        await db_manager.dispose()


async def main() -> None:
    settings = get_settings()
    configure_logging(log_level=settings.quant_log_level, log_format=settings.quant_log_format)
    logger.info("alert_engine_worker_starting")
    while True:
        await evaluate_cycle()
        await asyncio.sleep(15)


if __name__ == "__main__":
    asyncio.run(main())
