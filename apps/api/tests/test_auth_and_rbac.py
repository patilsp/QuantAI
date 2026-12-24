"""End-to-end Phase 1 tests: Argon2id, Fernet vault, sessions, rate limit, RBAC, isolation."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.crypto import VaultCipher
from quant_api.auth.passwords import hash_password, verify_password
from quant_api.cli.provision_owner import bootstrap_owner_from_settings, provision_owner_user
from quant_api.config import Settings
from quant_api.db.base import Base
from quant_api.db.models import AuditEvent
from quant_api.db.session import DatabaseManager
from quant_api.factory import create_app
from quant_core.enums import Role


class FixedClock:
    def __init__(self, dt: datetime) -> None:
        self._dt = dt

    def now_utc(self) -> datetime:
        return self._dt


class FailingRedisClient:
    async def get(self, _key: str) -> None:
        raise ConnectionError("redis offline")

    async def setex(self, _key: str, _ttl: int, _value: str) -> None:
        raise ConnectionError("redis offline")

    async def delete(self, _key: str) -> None:
        raise ConnectionError("redis offline")

    async def incr(self, _key: str) -> int:
        raise ConnectionError("redis offline")

    async def expire(self, _key: str, _ttl: int) -> None:
        raise ConnectionError("redis offline")


class OfflineRedisManager:
    def __init__(self) -> None:
        self.client = FailingRedisClient()

    async def ping(self) -> tuple[bool, float | None, str | None]:
        return False, None, "redis_unreachable"

    async def close(self) -> None:
        return None


@pytest.fixture
async def auth_env() -> AsyncIterator[tuple[AsyncClient, DatabaseManager]]:
    db_manager = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db_manager.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    settings = Settings(
        quant_env="test",
        quant_log_format="console",
        quant_log_level="WARNING",
        quant_cors_origins=["http://localhost:3000"],
    )
    app = create_app(
        settings=settings,
        db_manager=db_manager,
        redis_manager=OfflineRedisManager(),  # type: ignore[arg-type]
        clock=FixedClock(datetime(2026, 12, 1, 5, 0, 0, tzinfo=UTC)),
    )

    async for session in db_manager.session():
        await provision_owner_user(
            db=session,
            email="owner@quant.in",
            display_name="Primary Owner",
            password="OwnerStrongPassword!123",
            initial_capital_inr=Decimal("100000.00"),
        )
        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client, db_manager

    await db_manager.dispose()


def test_argon2id_password_hashing_and_verification() -> None:
    hashed = hash_password("StrongPassphrase!2026")
    assert hashed != "StrongPassphrase!2026"
    assert verify_password("StrongPassphrase!2026", hashed) is True
    assert verify_password("WrongPassphrase!2026", hashed) is False
    assert verify_password("StrongPassphrase!2026", None) is False

    with pytest.raises(ValueError, match="at least 12"):
        hash_password("short")


def test_vault_cipher_round_trip_and_tamper_rejection() -> None:
    cipher = VaultCipher("a-very-strong-local-test-vault-master-key-123456")
    secret_token = "dhan_token_never_plaintext_999"
    encrypted = cipher.encrypt(secret_token)
    assert secret_token.encode("utf-8") not in encrypted
    assert cipher.decrypt(encrypted) == secret_token

    with pytest.raises(ValueError, match="Failed to decrypt"):
        cipher.decrypt(b"corrupted-ciphertext")


async def test_provision_owner_is_idempotent(
    auth_env: tuple[AsyncClient, DatabaseManager],
) -> None:
    _, db_manager = auth_env
    async for session in db_manager.session():
        user, created = await provision_owner_user(
            db=session,
            email="OWNER@QUANT.IN",
            display_name="Primary Owner",
            password="OwnerStrongPassword!123",
        )
        assert created is False
        assert user.role == Role.OWNER_ADMIN.value


async def test_unauthenticated_protected_routes_return_401(
    auth_env: tuple[AsyncClient, DatabaseManager],
) -> None:
    client, _ = auth_env
    for path in ("/api/v1/auth/me", "/api/v1/profile", "/api/v1/admin/users"):
        res = await client.get(path)
        assert res.status_code == 401
        assert res.json()["error"]["code"] == "UNAUTHENTICATED"


async def test_login_me_logout_and_revocation_with_redis_fallback(
    auth_env: tuple[AsyncClient, DatabaseManager],
) -> None:
    client, _ = auth_env
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@quant.in", "password": "OwnerStrongPassword!123"},
    )
    assert login_res.status_code == 200
    cookie_header = login_res.headers.get("set-cookie", "")
    assert "HttpOnly" in cookie_header
    assert "SameSite=lax" in cookie_header.lower() or "samesite=lax" in cookie_header.lower()

    me_res = await client.get("/api/v1/auth/me")
    assert me_res.status_code == 200
    me_body = me_res.json()
    assert me_body["user"]["email"] == "owner@quant.in"
    assert me_body["user"]["role"] == "owner_admin"
    assert Decimal(me_body["profile"]["initial_capital_inr"]) == Decimal("100000.00")

    logout_res = await client.post("/api/v1/auth/logout")
    assert logout_res.status_code == 200

    after_logout = await client.get("/api/v1/auth/me")
    assert after_logout.status_code == 401


async def test_rbac_user_provisioning_isolation_and_suspension(
    auth_env: tuple[AsyncClient, DatabaseManager],
) -> None:
    client, _ = auth_env

    # 1. Owner logs in and provisions trader + viewer
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@quant.in", "password": "OwnerStrongPassword!123"},
    )
    assert res.status_code == 200

    trader_res = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "trader@quant.in",
            "display_name": "Trusted Trader",
            "role": "trader",
            "initial_password": "TraderStrongPassword!123",
            "initial_capital_inr": "150000.00",
        },
    )
    assert trader_res.status_code == 201
    trader_id = trader_res.json()["id"]

    viewer_res = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "viewer@quant.in",
            "display_name": "Readonly Viewer",
            "role": "viewer",
            "initial_password": "ViewerStrongPassword!123",
        },
    )
    assert viewer_res.status_code == 201

    list_res = await client.get("/api/v1/admin/users")
    assert list_res.status_code == 200
    assert len(list_res.json()["items"]) == 3

    await client.post("/api/v1/auth/logout")

    # 2. Trader logs in: can update own capital, cannot access admin users
    await client.post(
        "/api/v1/auth/login",
        json={"email": "trader@quant.in", "password": "TraderStrongPassword!123"},
    )
    assert (await client.get("/api/v1/admin/users")).status_code == 403

    patch_res = await client.patch(
        "/api/v1/profile",
        json={"initial_capital_inr": "225000.00"},
    )
    assert patch_res.status_code == 200
    assert Decimal(patch_res.json()["initial_capital_inr"]) == Decimal("225000.00")
    await client.post("/api/v1/auth/logout")

    # 3. Viewer logs in: read-only on profile, 403 on PATCH /profile and /admin/users
    await client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@quant.in", "password": "ViewerStrongPassword!123"},
    )
    assert (await client.get("/api/v1/profile")).status_code == 200
    assert (await client.patch("/api/v1/profile", json={"display_name": "Hack"})).status_code == 403
    assert (await client.get("/api/v1/admin/users")).status_code == 403
    await client.post("/api/v1/auth/logout")

    # 4. Owner confirms isolation (owner capital unchanged at 100000.00) and suspends trader
    await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@quant.in", "password": "OwnerStrongPassword!123"},
    )
    owner_profile = await client.get("/api/v1/profile")
    assert Decimal(owner_profile.json()["initial_capital_inr"]) == Decimal("100000.00")

    suspend_res = await client.patch(
        f"/api/v1/admin/users/{trader_id}",
        json={"status": "suspended"},
    )
    assert suspend_res.status_code == 200
    assert suspend_res.json()["status"] == "suspended"
    await client.post("/api/v1/auth/logout")

    # 5. Suspended trader cannot log in
    blocked_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "trader@quant.in", "password": "TraderStrongPassword!123"},
    )
    assert blocked_login.status_code == 403
    assert blocked_login.json()["error"]["code"] == "ACCOUNT_INACTIVE"


async def test_login_rate_limiter_and_csrf_origin_rejection(
    auth_env: tuple[AsyncClient, DatabaseManager],
) -> None:
    client, db_manager = auth_env

    # Cross-origin POST rejected
    csrf_res = await client.post(
        "/api/v1/auth/login",
        headers={"Origin": "https://evil.example.com"},
        json={"email": "owner@quant.in", "password": "OwnerStrongPassword!123"},
    )
    assert csrf_res.status_code == 403
    assert csrf_res.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"

    # 5 failed logins -> 6th returns 429 RATE_LIMITED
    for _ in range(5):
        r = await client.post(
            "/api/v1/auth/login",
            json={"email": "owner@quant.in", "password": "WrongPassword!999"},
        )
        assert r.status_code == 401

    limited = await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@quant.in", "password": "OwnerStrongPassword!123"},
    )
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "RATE_LIMITED"

    async for session in db_manager.session():
        assert isinstance(session, AsyncSession)
        events = (
            (
                await session.execute(
                    select(AuditEvent).where(AuditEvent.event_type == "auth.rate_limited")
                )
            )
            .scalars()
            .all()
        )
        assert len(events) == 1


@pytest.mark.asyncio
async def test_bootstrap_owner_from_settings_noop_and_idempotent(
    auth_env: tuple[AsyncClient, DatabaseManager],
) -> None:
    _client, db_manager = auth_env

    unset_settings = Settings(quant_env="test")
    async for session in db_manager.session():
        user, created = await bootstrap_owner_from_settings(db=session, settings=unset_settings)
        assert user is None
        assert created is False

    configured_settings = Settings(
        quant_env="test",
        quant_bootstrap_owner_email="bootstrap@quant.in",
        quant_bootstrap_owner_password=SecretStr("BootstrapStrong!2026"),
        quant_bootstrap_owner_name="Bootstrap Owner",
    )
    async for session in db_manager.session():
        user1, created1 = await bootstrap_owner_from_settings(
            db=session, settings=configured_settings
        )
        await session.commit()
        assert user1 is not None
        assert created1 is True
        assert user1.email == "bootstrap@quant.in"
        assert user1.role == Role.OWNER_ADMIN.value
        assert verify_password("BootstrapStrong!2026", user1.password_hash) is True

        user2, created2 = await bootstrap_owner_from_settings(
            db=session, settings=configured_settings
        )
        assert user2 is not None
        assert created2 is False
        assert user2.id == user1.id
