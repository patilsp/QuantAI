"""Market data persistence, encrypted DhanHQ token vault, and feed health services."""

import json
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from broker_dhan.auth import DhanCredentials
from broker_dhan.historical import NormalizedCandle
from broker_dhan.instrument_master import ParsedInstrument
from quant_api.auth.crypto import VaultCipher
from quant_api.db.models import (
    FeedHealthEvent,
    InstrumentMaster,
    MarketCandle,
    UserCredentialVault,
)
from quant_core.clock import MarketClock, get_nse_session_phase
from quant_core.data_quality import evaluate_data_quality
from quant_core.enums import DataQuality, FeedStatus

DHAN_PROVIDER_NAME = "dhanhq_v2"


async def store_dhan_credentials(
    *,
    db: AsyncSession,
    cipher: VaultCipher,
    clock: MarketClock,
    user_id: UUID,
    client_id: str,
    access_token: str,
    ttl_hours: int = 24,
) -> datetime:
    """Encrypt and upsert DhanHQ v2 credentials into user_credentials_vault."""
    now_utc = clock.now_utc()
    expires_at = now_utc + timedelta(hours=ttl_hours)
    serialized = json.dumps({"client_id": client_id, "access_token": access_token})
    ciphertext = cipher.encrypt(serialized)

    existing = (
        await db.execute(
            select(UserCredentialVault).where(
                UserCredentialVault.user_id == user_id,
                UserCredentialVault.provider == DHAN_PROVIDER_NAME,
            )
        )
    ).scalar_one_or_none()

    if existing is None:
        db.add(
            UserCredentialVault(
                user_id=user_id,
                provider=DHAN_PROVIDER_NAME,
                ciphertext=ciphertext,
                key_version=1,
                expires_at=expires_at,
                updated_at=now_utc,
            )
        )
    else:
        existing.ciphertext = ciphertext
        existing.expires_at = expires_at
        existing.updated_at = now_utc

    await db.flush()
    return expires_at


async def load_dhan_credentials(
    *,
    db: AsyncSession,
    cipher: VaultCipher,
    user_id: UUID,
) -> DhanCredentials | None:
    """Decrypt DhanHQ credentials for backend/worker use only (never return via API)."""
    row = (
        await db.execute(
            select(UserCredentialVault).where(
                UserCredentialVault.user_id == user_id,
                UserCredentialVault.provider == DHAN_PROVIDER_NAME,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        return None
    raw = json.loads(cipher.decrypt(row.ciphertext))
    return DhanCredentials(
        client_id=str(raw["client_id"]),
        access_token=str(raw["access_token"]),
        expires_at_utc=row.expires_at,
    )


async def get_latest_dhan_token_expiry(db: AsyncSession) -> tuple[bool, datetime | None]:
    """Return (is_configured, expires_at_utc) without ever touching plaintext secrets."""
    row = (
        await db.execute(
            select(UserCredentialVault)
            .where(UserCredentialVault.provider == DHAN_PROVIDER_NAME)
            .order_by(UserCredentialVault.updated_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if row is None:
        return False, None
    exp = row.expires_at
    if exp is not None and exp.tzinfo is None:
        exp = exp.replace(tzinfo=UTC)
    return True, exp


async def sync_instruments_to_db(
    *,
    db: AsyncSession,
    instruments: list[ParsedInstrument],
    valid_from: date,
) -> int:
    """Idempotently upsert parsed DhanHQ instruments for `valid_from`. Returns count inserted."""
    inserted = 0
    for item in instruments:
        existing = (
            await db.execute(
                select(InstrumentMaster).where(
                    InstrumentMaster.exchange == item.exchange,
                    InstrumentMaster.segment == item.segment,
                    InstrumentMaster.security_id == item.security_id,
                    InstrumentMaster.valid_from == valid_from,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            continue

        db.add(
            InstrumentMaster(
                exchange=item.exchange,
                segment=item.segment,
                security_id=item.security_id,
                underlying=item.underlying,
                instrument_type=item.instrument_type,
                trading_symbol=item.trading_symbol,
                expiry_date=item.expiry_date,
                strike_price=item.strike_price,
                option_type=item.option_type,
                lot_size=item.lot_size,
                tick_size=item.tick_size,
                valid_from=valid_from,
                source="dhanhq_v2",
                schema_version=1,
            )
        )
        inserted += 1

    await db.flush()
    return inserted


async def upsert_candles_to_db(
    *,
    db: AsyncSession,
    instrument_id: UUID,
    candles: list[NormalizedCandle],
) -> int:
    """Idempotently persist normalized candles preserving NULL volume/OI."""
    inserted = 0
    for bar in candles:
        existing = (
            await db.execute(
                select(MarketCandle).where(
                    MarketCandle.instrument_id == instrument_id,
                    MarketCandle.timeframe == bar.timeframe,
                    MarketCandle.candle_exchange_ts == bar.candle_exchange_ts,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            existing.open = bar.open
            existing.high = bar.high
            existing.low = bar.low
            existing.close = bar.close
            existing.volume = bar.volume
            existing.open_interest = bar.open_interest
            existing.received_ts = bar.received_ts
            continue

        db.add(
            MarketCandle(
                instrument_id=instrument_id,
                timeframe=bar.timeframe,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                volume=bar.volume,
                open_interest=bar.open_interest,
                candle_exchange_ts=bar.candle_exchange_ts,
                received_ts=bar.received_ts,
                source="dhanhq_v2",
                schema_version=1,
            )
        )
        inserted += 1

    await db.flush()
    return inserted


async def get_feed_health_snapshot(
    *,
    db: AsyncSession,
    clock: MarketClock,
) -> tuple[FeedStatus, DataQuality, int | None, int, datetime | None]:
    """Derive current FeedStatus and DataQuality from latest recorded health event."""
    now_utc = clock.now_utc()
    latest = (
        await db.execute(
            select(FeedHealthEvent).order_by(FeedHealthEvent.occurred_at.desc()).limit(1)
        )
    ).scalar_one_or_none()

    if latest is None:
        return FeedStatus.DISCONNECTED, DataQuality.UNKNOWN, None, 0, None

    occurred = (
        latest.occurred_at.replace(tzinfo=UTC)
        if latest.occurred_at.tzinfo is None
        else latest.occurred_at.astimezone(UTC)
    )
    feed_status = FeedStatus(latest.feed_status)
    quality = evaluate_data_quality(
        now_utc=now_utc,
        last_received_ts=occurred,
        last_exchange_ts=None,
        feed_status=feed_status,
        session_phase=get_nse_session_phase(now_utc),
    )
    return feed_status, quality, latest.clock_skew_ms, latest.reconnect_count, occurred
