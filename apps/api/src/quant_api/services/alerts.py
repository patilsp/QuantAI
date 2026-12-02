"""Smart Alert evaluation, idempotent event persistence, and Telegram Bot delivery."""

import asyncio
import json
from typing import Any
from uuid import UUID

import httpx
from quant_core.alerts import (
    AlertContext,
    compute_alert_dedupe_key,
    evaluate_alert_rule,
)
from quant_core.clock import MarketClock
from quant_core.enums import AlertStatus
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.crypto import VaultCipher
from quant_api.db.models import AlertDelivery, AlertEvent, AlertRule, UserCredentialVault
from quant_api.logging import get_logger

logger = get_logger(__name__)

TELEGRAM_PROVIDER_NAME = "telegram_bot"


async def store_telegram_credentials(
    *,
    db: AsyncSession,
    cipher: VaultCipher,
    clock: MarketClock,
    user_id: UUID,
    bot_token: str,
    chat_id: str,
) -> None:
    """Encrypt and store per-user Telegram bot token and chat_id in vault."""
    now_utc = clock.now_utc()
    ciphertext = cipher.encrypt(json.dumps({"bot_token": bot_token, "chat_id": chat_id}))
    existing = (
        await db.execute(
            select(UserCredentialVault).where(
                UserCredentialVault.user_id == user_id,
                UserCredentialVault.provider == TELEGRAM_PROVIDER_NAME,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            UserCredentialVault(
                user_id=user_id,
                provider=TELEGRAM_PROVIDER_NAME,
                ciphertext=ciphertext,
                key_version=1,
                updated_at=now_utc,
            )
        )
    else:
        existing.ciphertext = ciphertext
        existing.updated_at = now_utc
    await db.flush()


async def load_telegram_credentials(
    *,
    db: AsyncSession,
    cipher: VaultCipher,
    user_id: UUID,
) -> tuple[str, str] | None:
    """Return (bot_token, chat_id) for outbound delivery only (never log or return via API)."""
    row = (
        await db.execute(
            select(UserCredentialVault).where(
                UserCredentialVault.user_id == user_id,
                UserCredentialVault.provider == TELEGRAM_PROVIDER_NAME,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        return None
    data = json.loads(cipher.decrypt(row.ciphertext))
    return str(data["bot_token"]), str(data["chat_id"])


async def send_telegram_message(
    *,
    bot_token: str,
    chat_id: str,
    text: str,
    http_client: httpx.AsyncClient | None = None,
    max_retries: int = 3,
) -> tuple[bool, str | None]:
    """Send a message via official Telegram Bot API with 5s timeout and 429 retry backoff."""
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    owned = http_client is None
    client = http_client or httpx.AsyncClient(timeout=5.0)
    try:
        for attempt in range(max_retries):
            try:
                response = await client.post(
                    url,
                    json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
                )
                if response.status_code == 200:
                    return True, None
                if response.status_code == 429 and attempt < max_retries - 1:
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue
                return False, f"telegram_http_{response.status_code}"
            except Exception as exc:  # noqa: BLE001
                logger.warning("telegram_delivery_error", error_type=type(exc).__name__)
                if attempt < max_retries - 1:
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue
                return False, type(exc).__name__
        return False, "telegram_retries_exhausted"
    finally:
        if owned:
            await client.aclose()


async def evaluate_and_record_alert(
    *,
    db: AsyncSession,
    clock: MarketClock,
    rule: AlertRule,
    context: AlertContext,
    snapshot: dict[str, Any],
) -> AlertEvent | None:
    """Evaluate a rule and idempotently persist AlertEvent + AlertDelivery rows."""
    if not rule.enabled:
        return None

    evaluation = evaluate_alert_rule(
        rule_type=rule.rule_type,
        condition=rule.condition_json,
        context=context,
    )
    if not evaluation.triggered or evaluation.status is None:
        return None

    now_utc = clock.now_utc()
    dedupe_key = compute_alert_dedupe_key(
        rule_id=str(rule.id),
        occurred_at_utc=now_utc,
        cooldown_seconds=rule.cooldown_seconds,
    )

    existing = (
        await db.execute(select(AlertEvent).where(AlertEvent.dedupe_key == dedupe_key))
    ).scalar_one_or_none()
    if existing is not None:
        return None

    event = AlertEvent(
        rule_id=rule.id,
        user_id=rule.user_id,
        dedupe_key=dedupe_key,
        status=evaluation.status.value,
        severity=rule.severity,
        title=f"{rule.name} ({evaluation.reason})",
        trigger_snapshot_json={**snapshot, "reason": evaluation.reason},
        data_quality=context.data_quality.value,
        occurred_at=now_utc,
    )
    db.add(event)
    await db.flush()

    if evaluation.status == AlertStatus.FIRED:
        for channel in rule.channels_json or ["in_app"]:
            is_in_app = channel == "in_app"
            db.add(
                AlertDelivery(
                    event_id=event.id,
                    channel=channel,
                    delivery_status="sent" if is_in_app else "pending",
                    attempts=1 if is_in_app else 0,
                    sent_at=now_utc if is_in_app else None,
                )
            )
        await db.flush()

    return event
