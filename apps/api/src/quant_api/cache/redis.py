"""Async Redis client wrapper and readiness health probe."""

import asyncio
from time import perf_counter

from redis.asyncio import Redis

from quant_api.config import Settings
from quant_api.logging import get_logger

logger = get_logger(__name__)

_PING_TIMEOUT_SECONDS = 2.0


class RedisManager:
    """Manages an async Redis connection pool."""

    def __init__(self, redis_url: str) -> None:
        self._client: Redis = Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_connect_timeout=_PING_TIMEOUT_SECONDS,
            socket_timeout=_PING_TIMEOUT_SECONDS,
        )

    @property
    def client(self) -> Redis:
        return self._client

    async def ping(self) -> tuple[bool, float | None, str | None]:
        """Return (is_healthy, latency_ms, sanitized_error_code)."""
        started = perf_counter()
        try:
            async with asyncio.timeout(_PING_TIMEOUT_SECONDS):
                pong = await self._client.ping()
            latency_ms = round((perf_counter() - started) * 1000.0, 2)
            return bool(pong), latency_ms, None
        except Exception as exc:  # noqa: BLE001
            logger.warning("redis_ping_failed", error_type=type(exc).__name__)
            return False, None, "redis_unreachable"

    async def close(self) -> None:
        await self._client.aclose()


def create_redis_manager(settings: Settings) -> RedisManager:
    return RedisManager(settings.redis_url)
