"""Shared pytest fixtures for Quant AI API tests."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient

from quant_api.config import Settings
from quant_api.factory import create_app


class FakeClock:
    def __init__(self, fixed_utc: datetime) -> None:
        self._fixed_utc = fixed_utc

    def now_utc(self) -> datetime:
        return self._fixed_utc


class StubDatabaseManager:
    def __init__(self, *, healthy: bool = True, error: str | None = None) -> None:
        self.healthy = healthy
        self.error = error

    async def ping(self) -> tuple[bool, float | None, str | None]:
        if self.healthy:
            return True, 1.25, None
        return False, None, self.error or "database unreachable"

    async def dispose(self) -> None:
        return None


class StubRedisManager:
    def __init__(self, *, healthy: bool = True, error: str | None = None) -> None:
        self.healthy = healthy
        self.error = error

    async def ping(self) -> tuple[bool, float | None, str | None]:
        if self.healthy:
            return True, 0.45, None
        return False, None, self.error or "redis unreachable"

    async def close(self) -> None:
        return None


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        quant_env="test",
        quant_log_format="console",
        quant_log_level="WARNING",
    )


@pytest.fixture
async def healthy_client(test_settings: Settings) -> AsyncIterator[AsyncClient]:
    # 2026-12-01 05:00:00 UTC == 10:30:00 IST (Tuesday, NSE OPEN)
    app = create_app(
        settings=test_settings,
        db_manager=StubDatabaseManager(healthy=True),  # type: ignore[arg-type]
        redis_manager=StubRedisManager(healthy=True),  # type: ignore[arg-type]
        clock=FakeClock(datetime(2026, 12, 1, 5, 0, 0, tzinfo=UTC)),
    )
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client


@pytest.fixture
async def degraded_client(test_settings: Settings) -> AsyncIterator[AsyncClient]:
    app = create_app(
        settings=test_settings,
        db_manager=StubDatabaseManager(healthy=False, error="connection refused"),  # type: ignore[arg-type]
        redis_manager=StubRedisManager(healthy=True),  # type: ignore[arg-type]
        clock=FakeClock(datetime(2026, 12, 1, 5, 0, 0, tzinfo=UTC)),
    )
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client
