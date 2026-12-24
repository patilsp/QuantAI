"""Redis-backed login rate limiter with graceful in-memory fallback."""

from collections import defaultdict, deque
from contextlib import suppress
from time import monotonic

from quant_api.cache.redis import RedisManager
from quant_api.logging import get_logger

logger = get_logger(__name__)

_WINDOW_SECONDS = 900  # 15 minutes
_MAX_ATTEMPTS = 5
_REDIS_PREFIX = "auth:login_rl:"


class LoginRateLimiter:
    """Enforces 5 login attempts per 15 minutes per (IP, email) key."""

    def __init__(
        self, max_attempts: int = _MAX_ATTEMPTS, window_seconds: int = _WINDOW_SECONDS
    ) -> None:
        self._max_attempts = max_attempts
        self._window_seconds = window_seconds
        self._fallback_buckets: dict[str, deque[float]] = defaultdict(deque)

    async def check_and_increment(self, redis_manager: RedisManager, key: str) -> bool:
        """Return True if request is allowed, False if rate limit exceeded."""
        redis_key = f"{_REDIS_PREFIX}{key}"
        try:
            count = int(await redis_manager.client.incr(redis_key))
            if count == 1:
                await redis_manager.client.expire(redis_key, self._window_seconds)
            return count <= self._max_attempts
        except Exception as exc:  # noqa: BLE001
            logger.warning("rate_limit_redis_fallback", error_type=type(exc).__name__)
            return self._check_fallback(key)

    async def reset(self, redis_manager: RedisManager, key: str) -> None:
        """Clear attempts after a successful login."""
        self._fallback_buckets.pop(key, None)
        with suppress(Exception):
            await redis_manager.client.delete(f"{_REDIS_PREFIX}{key}")

    def _check_fallback(self, key: str) -> bool:
        now = monotonic()
        bucket = self._fallback_buckets[key]
        cutoff = now - self._window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        bucket.append(now)
        return len(bucket) <= self._max_attempts
