"""Live PostgreSQL 16 + Redis 7 readiness integration test.

Runs automatically in CI (when QUANT_RUN_INTEGRATION_TESTS=1) or locally
after `docker compose up -d postgres redis`.
"""

import os

import pytest
from httpx import ASGITransport, AsyncClient

from quant_api.config import Settings
from quant_api.factory import create_app


@pytest.mark.skipif(
    os.getenv("QUANT_RUN_INTEGRATION_TESTS") != "1",
    reason="Live Postgres/Redis integration tests disabled (set QUANT_RUN_INTEGRATION_TESTS=1).",
)
async def test_live_readiness_against_real_postgres_and_redis() -> None:
    settings = Settings()
    app = create_app(settings=settings)
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://integration-test",
    ) as client:
        response = await client.get("/api/v1/health/ready")
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "ready"
        assert payload["dependencies"]["postgres"]["status"] == "up"
        assert payload["dependencies"]["redis"]["status"] == "up"
    await app.state.redis_manager.close()
    await app.state.db_manager.dispose()
