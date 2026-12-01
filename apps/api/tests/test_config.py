"""Tests for configuration validation and production secret guardrails."""

from decimal import Decimal

import pytest
from pydantic import SecretStr, ValidationError
from quant_core.enums import Instrument

from quant_api.config import Settings
from quant_api.db.session import prepare_async_database_url


def test_settings_rejects_non_positive_capital() -> None:
    with pytest.raises(ValidationError):
        Settings(quant_initial_capital_inr=Decimal("0"))


def test_settings_rejects_context_only_instrument_as_tradeable() -> None:
    with pytest.raises(ValidationError):
        Settings(quant_allowed_instruments=[Instrument.INDIAVIX])


def test_production_rejects_placeholder_session_secret() -> None:
    with pytest.raises(ValidationError, match="QUANT_SESSION_SECRET"):
        Settings(
            quant_env="production",
            quant_cors_origins=["https://quant.example.in"],
            database_url="postgresql+asyncpg://quantai:real_strong_pass@db:5432/quantai",
        )


def test_production_rejects_placeholder_database_url() -> None:
    with pytest.raises(ValidationError, match="DATABASE_URL"):
        Settings(
            quant_env="production",
            quant_cors_origins=["https://quant.example.in"],
            quant_session_secret=SecretStr("x" * 48),
            quant_vault_master_key=SecretStr("y" * 48),
            database_url="postgresql+asyncpg://quantai:change_me_local_only@db:5432/quantai",
        )


def test_production_rejects_localhost_cors_origin() -> None:
    with pytest.raises(ValidationError, match="QUANT_CORS_ORIGINS"):
        Settings(
            quant_env="production",
            quant_cors_origins=["http://localhost:3000"],
            quant_session_secret=SecretStr("x" * 48),
            quant_vault_master_key=SecretStr("y" * 48),
            database_url="postgresql+asyncpg://quantai:real_strong_pass@db:5432/quantai",
        )


def test_production_accepts_hardened_configuration() -> None:
    cfg = Settings(
        quant_env="production",
        quant_cors_origins=["https://quant.example.in"],
        quant_session_secret=SecretStr("a9f8e7d6c5b4a392817263544536271890abcdef12345678"),
        quant_vault_master_key=SecretStr("b8e7d6c5a4f392817263544536271890abcdef1234567890"),
        database_url="postgresql+asyncpg://quantai:real_strong_pass@db:5432/quantai",
    )
    assert cfg.quant_env == "production"
    assert cfg.session_cookie_secure is True


def test_production_rejects_placeholder_vault_key() -> None:
    with pytest.raises(ValidationError, match="QUANT_VAULT_MASTER_KEY"):
        Settings(
            quant_env="production",
            quant_cors_origins=["https://quant.example.in"],
            quant_session_secret=SecretStr("a9f8e7d6c5b4a392817263544536271890abcdef12345678"),
            database_url="postgresql+asyncpg://quantai:real_strong_pass@db:5432/quantai",
        )


def test_prepare_async_database_url_normalizes_neon_ssl_url() -> None:
    neon_url = (
        "postgresql://neondb_owner:secret@ep-cool-123.ap-southeast-1.aws.neon.tech/"
        "neondb?sslmode=require&channel_binding=require"
    )
    normalized, connect_args = prepare_async_database_url(neon_url)
    assert normalized == (
        "postgresql+asyncpg://neondb_owner:secret@"
        "ep-cool-123.ap-southeast-1.aws.neon.tech/neondb"
    )
    assert connect_args == {"ssl": True}


def test_prepare_async_database_url_leaves_sqlite_untouched() -> None:
    url, connect_args = prepare_async_database_url("sqlite+aiosqlite:///:memory:")
    assert url == "sqlite+aiosqlite:///:memory:"
    assert connect_args == {}
