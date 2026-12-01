"""Tests for health, readiness, and system info endpoints."""

from httpx import AsyncClient


async def test_liveness_returns_ok_and_request_id(healthy_client: AsyncClient) -> None:
    response = await healthy_client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert "x-request-id" in response.headers

    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["environment"] == "test"
    assert payload["version"] == "0.1.0"


async def test_readiness_returns_200_when_dependencies_up(
    healthy_client: AsyncClient,
) -> None:
    response = await healthy_client.get("/api/v1/health/ready")
    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["dependencies"]["postgres"]["status"] == "up"
    assert payload["dependencies"]["redis"]["status"] == "up"


async def test_readiness_returns_503_when_dependency_down(
    degraded_client: AsyncClient,
) -> None:
    response = await degraded_client.get("/api/v1/health/ready")
    assert response.status_code == 503

    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["dependencies"]["postgres"]["status"] == "down"
    assert payload["dependencies"]["postgres"]["error"] == "connection refused"
    assert payload["dependencies"]["redis"]["status"] == "up"


async def test_system_info_reports_governance_and_ist_session(
    healthy_client: AsyncClient,
) -> None:
    response = await healthy_client.get("/api/v1/system/info")
    assert response.status_code == 200

    payload = response.json()
    assert payload["app_name"] == "Quant AI"
    assert payload["timezone"] == "Asia/Kolkata"
    assert payload["market_session_phase"] == "open"
    assert payload["allowed_instruments"] == ["NIFTY", "BANKNIFTY"]
    assert payload["governance"]["live_trading_enabled"] is False
    assert payload["governance"]["order_placement_available"] is False
    assert payload["governance"]["public_registration_enabled"] is False
    assert payload["governance"]["execution_mode"] == "manual_only"
    assert payload["governance"]["allowed_side"] == "BUY"
    assert payload["governance"]["allowed_product_type"] == "INTRADAY"
