"""Server-side opaque session management with PostgreSQL persistence and Redis cache."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.cache.redis import RedisManager
from quant_api.db.models import User, UserSession
from quant_api.logging import get_logger
from quant_core.clock import MarketClock
from quant_core.enums import UserStatus

logger = get_logger(__name__)

_REDIS_SESSION_PREFIX = "auth:session:"


def generate_session_token() -> str:
    """Return a 256-bit URL-safe opaque session token."""
    return secrets.token_urlsafe(32)


def hash_session_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest stored in PostgreSQL and Redis."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


async def create_session(
    *,
    db: AsyncSession,
    redis_manager: RedisManager,
    clock: MarketClock,
    user: User,
    ttl_hours: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[str, UserSession]:
    """Create an opaque server-side session in Postgres and warm Redis cache."""
    raw_token = generate_session_token()
    token_digest = hash_session_token(raw_token)
    now_utc = clock.now_utc()
    expires_at = now_utc + timedelta(hours=ttl_hours)

    session_row = UserSession(
        user_id=user.id,
        token_hash=token_digest,
        expires_at=expires_at,
        ip_address=ip_address,
        user_agent=user_agent,
        created_at=now_utc,
    )
    db.add(session_row)
    await db.flush()

    try:
        await redis_manager.client.setex(
            f"{_REDIS_SESSION_PREFIX}{token_digest}",
            ttl_hours * 3600,
            str(user.id),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("session_redis_cache_write_failed", error_type=type(exc).__name__)

    return raw_token, session_row


async def resolve_active_session(
    *,
    db: AsyncSession,
    redis_manager: RedisManager,
    clock: MarketClock,
    raw_token: str,
) -> tuple[UserSession, User] | None:
    """Resolve and validate an opaque session token; falls back cleanly if Redis is down."""
    token_digest = hash_session_token(raw_token)

    try:
        await redis_manager.client.get(f"{_REDIS_SESSION_PREFIX}{token_digest}")
    except Exception as exc:  # noqa: BLE001
        logger.warning("session_redis_cache_read_failed", error_type=type(exc).__name__)

    stmt = (
        select(UserSession, User)
        .join(User, User.id == UserSession.user_id)
        .where(UserSession.token_hash == token_digest)
    )
    row = (await db.execute(stmt)).first()
    if row is None:
        return None

    session_row: UserSession = row[0]
    user: User = row[1]
    now_utc = clock.now_utc()

    if session_row.revoked_at is not None or _as_utc(session_row.expires_at) <= now_utc:
        return None

    if user.status != UserStatus.ACTIVE.value:
        session_row.revoked_at = now_utc
        await db.flush()
        await _delete_redis_session(redis_manager, token_digest)
        return None

    return session_row, user


async def revoke_session(
    *,
    db: AsyncSession,
    redis_manager: RedisManager,
    clock: MarketClock,
    session_row: UserSession,
) -> None:
    """Revoke a session in PostgreSQL and remove it from Redis."""
    session_row.revoked_at = clock.now_utc()
    await db.flush()
    await _delete_redis_session(redis_manager, session_row.token_hash)


async def _delete_redis_session(redis_manager: RedisManager, token_digest: str) -> None:
    try:
        await redis_manager.client.delete(f"{_REDIS_SESSION_PREFIX}{token_digest}")
    except Exception as exc:  # noqa: BLE001
        logger.warning("session_redis_cache_delete_failed", error_type=type(exc).__name__)


async def record_audit_event(
    *,
    db: AsyncSession,
    clock: MarketClock,
    event_type: str,
    actor_user_id: UUID | None,
    request_id: str | None,
    payload: dict[str, Any],
    source: str = "quant_api.auth",
) -> None:
    """Append an immutable audit event without storing secrets."""
    from quant_api.db.models import AuditEvent

    db.add(
        AuditEvent(
            event_type=event_type,
            actor_user_id=actor_user_id,
            request_id=request_id,
            payload_json=payload,
            source=source,
            schema_version=1,
            occurred_at=clock.now_utc(),
        )
    )
    await db.flush()
