"""Async token-bucket rate limiter for DhanHQ API v2 limits."""

import asyncio
from time import monotonic


class DhanRateLimitError(RuntimeError):
    """Raised when DhanHQ API responds with RATE_LIMIT_ERROR (RL001) or HTTP 429."""

    def __init__(self, message: str, retry_after_seconds: float = 1.0) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class AsyncTokenBucket:
    """Simple, deterministic async token-bucket rate limiter."""

    def __init__(self, rate_per_second: float, capacity: int = 1) -> None:
        if rate_per_second <= 0:
            raise ValueError("rate_per_second must be positive.")
        if capacity < 1:
            raise ValueError("capacity must be >= 1.")
        self._rate = rate_per_second
        self._capacity = float(capacity)
        self._tokens = float(capacity)
        self._last_refill = monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            now = monotonic()
            elapsed = now - self._last_refill
            self._tokens = min(self._capacity, self._tokens + elapsed * self._rate)
            self._last_refill = now

            if self._tokens < 1.0:
                wait_seconds = (1.0 - self._tokens) / self._rate
                await asyncio.sleep(wait_seconds)
                self._tokens = 0.0
                self._last_refill = monotonic()
            else:
                self._tokens -= 1.0
