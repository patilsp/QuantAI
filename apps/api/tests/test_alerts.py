"""Phase 5 tests: deterministic alert evaluator, stale suppression, cooldowns, Telegram, and RBAC."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from quant_core.alerts import (
    AlertContext,
    compute_alert_dedupe_key,
    evaluate_alert_rule,
)
from quant_core.enums import AlertStatus, DataQuality, Role, UserStatus

from quant_api.auth.passwords import hash_password
from quant_api.cli.provision_owner import provision_owner_user
from quant_api.config import Settings
from quant_api.db.base import Base
from quant_api.db.models import AlertRule, User
from quant_api.db.session import DatabaseManager
from quant_api.factory import create_app
from quant_api.services.alerts import evaluate_and_record_alert, send_telegram_message


class FixedClock:
    def __init__(self, dt: datetime) -> None:
        self._dt = dt

    def now_utc(self) -> datetime:
        return self._dt


class OfflineRedisManager:
    async def ping(self) -> tuple[bool, float | None, str | None]:
        return False, None, "redis_unreachable"

    async def close(self) -> None:
        return None


def test_pure_alert_evaluator_and_stale_data_suppression() -> None:
    # Valid price breakout fires
    res = evaluate_alert_rule(
        rule_type="price",
        condition={"operator": "above", "threshold": "24500"},
        context=AlertContext(data_quality=DataQuality.VALID, spot_price=Decimal("24550")),
    )
    assert res.triggered is True
    assert res.status is AlertStatus.FIRED

    # Stale data suppresses market-derived rules (ADR-018)
    for rtype in ("price", "technical", "volatility"):
        suppressed = evaluate_alert_rule(
            rule_type=rtype,
            condition={"operator": "above", "threshold": "24500", "signal": "or_15m_above"},
            context=AlertContext(
                data_quality=DataQuality.STALE,
                spot_price=Decimal("25000"),
                or_15m_state="above",
                vix_spot=Decimal("25"),
            ),
        )
        assert suppressed.triggered is True
        assert suppressed.status is AlertStatus.SUPPRESSED

    # System health rule fires on stale data
    health = evaluate_alert_rule(
        rule_type="system_health",
        condition={},
        context=AlertContext(data_quality=DataQuality.STALE),
    )
    assert health.triggered is True
    assert health.status is AlertStatus.FIRED

    # Technical & news & VIX checks
    assert (
        evaluate_alert_rule(
            rule_type="technical",
            condition={"signal": "above_vwap"},
            context=AlertContext(
                data_quality=DataQuality.VALID, spot_price=Decimal("24500"), session_vwap=None
            ),
        ).triggered
        is False
    )
    assert (
        evaluate_alert_rule(
            rule_type="volatility",
            condition={"operator": "above", "threshold": "18"},
            context=AlertContext(data_quality=DataQuality.VALID, vix_spot=Decimal("19.5")),
        ).status
        is AlertStatus.FIRED
    )
    assert (
        evaluate_alert_rule(
            rule_type="news",
            condition={"min_impact": "high"},
            context=AlertContext(data_quality=DataQuality.UNKNOWN, news_impact_level="high"),
        ).status
        is AlertStatus.FIRED
    )

    # Cooldown bucketing dedupe key
    t0 = datetime(2026, 12, 2, 5, 0, 10, tzinfo=UTC)
    k1 = compute_alert_dedupe_key(rule_id="r1", occurred_at_utc=t0, cooldown_seconds=300)
    k2 = compute_alert_dedupe_key(
        rule_id="r1", occurred_at_utc=t0 + timedelta(seconds=120), cooldown_seconds=300
    )
    k3 = compute_alert_dedupe_key(
        rule_id="r1", occurred_at_utc=t0 + timedelta(seconds=310), cooldown_seconds=300
    )
    assert k1 == k2
    assert k1 != k3


async def test_telegram_delivery_retries_429_and_succeeds() -> None:
    attempts = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, json={"ok": False, "description": "Too Many Requests"})
        return httpx.Response(200, json={"ok": True})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        ok, err = await send_telegram_message(
            bot_token="123456:fake_bot_token",
            chat_id="99887766",
            text="Test alert",
            http_client=client,
        )
    assert ok is True
    assert err is None
    assert attempts == 2


@pytest.fixture
async def alerts_api_env() -> AsyncIterator[tuple[AsyncClient, DatabaseManager, FixedClock]]:
    db_manager = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db_manager.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    clock = FixedClock(datetime(2026, 12, 2, 5, 0, 15, tzinfo=UTC))
    app = create_app(
        settings=Settings(quant_env="test", quant_log_format="console", quant_log_level="WARNING"),
        db_manager=db_manager,
        redis_manager=OfflineRedisManager(),  # type: ignore[arg-type]
        clock=clock,
    )

    async for session in db_manager.session():
        await provision_owner_user(
            db=session,
            email="owner@quant.in",
            display_name="Owner",
            password="OwnerStrongPassword!123",
        )
        session.add_all(
            [
                User(
                    email="trader@quant.in",
                    display_name="Trader",
                    role=Role.TRADER.value,
                    status=UserStatus.ACTIVE.value,
                    password_hash=hash_password("TraderStrongPassword!123"),
                ),
                User(
                    email="viewer@quant.in",
                    display_name="Viewer",
                    role=Role.VIEWER.value,
                    status=UserStatus.ACTIVE.value,
                    password_hash=hash_password("ViewerStrongPassword!123"),
                ),
            ]
        )
        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client, db_manager, clock

    await db_manager.dispose()


async def test_alerts_crud_dedupe_isolation_and_rbac(
    alerts_api_env: tuple[AsyncClient, DatabaseManager, FixedClock],
) -> None:
    client, db_manager, clock = alerts_api_env

    # Owner creates a price alert rule
    await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@quant.in", "password": "OwnerStrongPassword!123"},
    )
    create_res = await client.post(
        "/api/v1/alerts/rules",
        json={
            "name": "NIFTY > 24500",
            "rule_type": "price",
            "instrument": "NIFTY",
            "condition_json": {"operator": "above", "threshold": "24500"},
            "severity": "high",
            "channels": ["in_app", "telegram"],
            "cooldown_seconds": 300,
        },
    )
    assert create_res.status_code == 201
    rule_id = create_res.json()["id"]

    # Configure encrypted Telegram credentials (never echoed back)
    tg_res = await client.post(
        "/api/v1/alerts/channels/telegram/config",
        json={"bot_token": "999999:secret_telegram_token_abc", "chat_id": "123456789"},
    )
    assert tg_res.status_code == 200
    assert "secret_telegram_token_abc" not in tg_res.text

    # Evaluate rule twice within same cooldown window -> only 1 event created
    async for session in db_manager.session():
        rule = await session.get(AlertRule, UUID(rule_id))
        assert rule is not None
        ctx = AlertContext(data_quality=DataQuality.VALID, spot_price=Decimal("24550"))
        ev1 = await evaluate_and_record_alert(
            db=session, clock=clock, rule=rule, context=ctx, snapshot={"spot": "24550"}
        )
        ev2 = await evaluate_and_record_alert(
            db=session, clock=clock, rule=rule, context=ctx, snapshot={"spot": "24560"}
        )
        await session.commit()
        assert ev1 is not None
        assert ev2 is None

    # Owner lists & acknowledges event
    events_res = await client.get("/api/v1/alerts/events")
    assert events_res.status_code == 200
    items = events_res.json()["items"]
    assert len(items) == 1
    ev_id = items[0]["id"]

    ack_res = await client.post(f"/api/v1/alerts/events/{ev_id}/acknowledge")
    assert ack_res.status_code == 200
    assert ack_res.json()["acknowledged_at"] is not None
    await client.post("/api/v1/auth/logout")

    # Trader isolation: sees 0 of owner's rules/events and gets 404 mutating owner's rule
    await client.post(
        "/api/v1/auth/login",
        json={"email": "trader@quant.in", "password": "TraderStrongPassword!123"},
    )
    assert len((await client.get("/api/v1/alerts/rules")).json()["items"]) == 0
    assert len((await client.get("/api/v1/alerts/events")).json()["items"]) == 0
    assert (await client.delete(f"/api/v1/alerts/rules/{rule_id}")).status_code == 404
    await client.post("/api/v1/auth/logout")

    # Viewer RBAC: read-only, gets 403 on rule creation
    await client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@quant.in", "password": "ViewerStrongPassword!123"},
    )
    assert (await client.get("/api/v1/alerts/rules")).status_code == 200
    assert (
        await client.post(
            "/api/v1/alerts/rules",
            json={
                "name": "Unauthorized Rule",
                "rule_type": "price",
                "instrument": "NIFTY",
                "condition_json": {"operator": "above", "threshold": "24500"},
            },
        )
    ).status_code == 403
