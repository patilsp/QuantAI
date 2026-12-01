"""Tests for canonical error envelopes and request ID sanitization."""

from httpx import AsyncClient


async def test_not_found_returns_canonical_error_envelope(
    healthy_client: AsyncClient,
) -> None:
    response = await healthy_client.get(
        "/api/v1/does-not-exist",
        headers={"X-Request-Id": "req-test-123"},
    )
    assert response.status_code == 404
    assert response.headers["x-request-id"] == "req-test-123"

    payload = response.json()
    assert "error" in payload
    assert payload["error"]["code"] == "NOT_FOUND"
    assert payload["error"]["request_id"] == "req-test-123"
    assert "occurred_at" in payload["error"]


async def test_invalid_request_id_header_is_replaced_with_uuid(
    healthy_client: AsyncClient,
) -> None:
    malicious_id = "bad id\r\nforged-header-" + ("x" * 80)
    response = await healthy_client.get(
        "/api/v1/health/live",
        headers={"X-Request-Id": "bad id with spaces and > 64 chars " + ("x" * 80)},
    )
    assert response.status_code == 200
    returned_id = response.headers["x-request-id"]
    assert returned_id != malicious_id
    assert len(returned_id) == 36
