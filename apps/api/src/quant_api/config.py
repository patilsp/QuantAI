"""Typed, environment-driven configuration for Quant AI API.

No credentials or secrets are ever hardcoded. Weak or placeholder production
secrets are rejected at startup.
"""

from decimal import Decimal
from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from quant_core.enums import Instrument
from quant_core.instruments import validate_tradeable_instrument

_FORBIDDEN_PROD_SECRET_MARKERS = ("change_me", "placeholder", "dev-only", "secret_key")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    quant_env: Literal["development", "test", "production"] = "development"
    quant_app_name: str = "Quant AI"
    quant_log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    quant_log_format: Literal["json", "console"] = "json"
    quant_timezone: str = "Asia/Kolkata"

    quant_api_host: str = "0.0.0.0"  # noqa: S104
    quant_api_port: int = 8000
    quant_cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    quant_initial_capital_inr: Decimal = Decimal("100000.00")
    quant_allowed_instruments: list[Instrument] = Field(
        default_factory=lambda: [Instrument.NIFTY, Instrument.BANKNIFTY]
    )

    database_url: str = "postgresql+asyncpg://quantai:change_me_local_only@localhost:5432/quantai"
    redis_url: str = "redis://localhost:6379/0"

    quant_session_secret: SecretStr = Field(
        default=SecretStr("dev-only-unsigned-placeholder-replace-in-env")
    )
    quant_session_cookie_name: str = "quantai_session"
    quant_session_ttl_hours: int = 12
    quant_session_cookie_secure: bool | None = None
    quant_vault_master_key: SecretStr = Field(
        default=SecretStr("dev-only-vault-placeholder-replace-in-env")
    )

    otel_service_name: str = "quant-api"
    otel_exporter_otlp_endpoint: str | None = None

    quant_agent_daily_token_budget: int = 250_000
    quant_agent_run_timeout_seconds: int = 60
    quant_agent_default_model: str = "deterministic-advisory-v1"

    quant_bootstrap_owner_email: str | None = None
    quant_bootstrap_owner_password: SecretStr | None = None
    quant_bootstrap_owner_name: str = "Owner"

    @property
    def session_cookie_secure(self) -> bool:
        if self.quant_session_cookie_secure is not None:
            return self.quant_session_cookie_secure
        return self.quant_env == "production"

    @field_validator("quant_initial_capital_inr")
    @classmethod
    def validate_capital_positive(cls, value: Decimal) -> Decimal:
        if value <= Decimal("0"):
            raise ValueError("QUANT_INITIAL_CAPITAL_INR must be strictly positive.")
        return value

    @field_validator("quant_allowed_instruments")
    @classmethod
    def validate_instruments(cls, instruments: list[Instrument]) -> list[Instrument]:
        if not instruments:
            raise ValueError("At least one tradeable instrument must be configured.")
        return [validate_tradeable_instrument(inst) for inst in instruments]

    @model_validator(mode="after")
    def validate_production_security(self) -> Self:
        if self.quant_env != "production":
            return self

        raw_secret = self.quant_session_secret.get_secret_value().strip()
        lowered_secret = raw_secret.lower()
        if len(raw_secret) < 32 or any(
            marker in lowered_secret for marker in _FORBIDDEN_PROD_SECRET_MARKERS
        ):
            raise ValueError(
                "QUANT_SESSION_SECRET must be a high-entropy secret (>=32 chars) in production."
            )

        raw_vault = self.quant_vault_master_key.get_secret_value().strip()
        lowered_vault = raw_vault.lower()
        if len(raw_vault) < 32 or any(
            marker in lowered_vault for marker in _FORBIDDEN_PROD_SECRET_MARKERS
        ):
            raise ValueError(
                "QUANT_VAULT_MASTER_KEY must be a high-entropy secret (>=32 chars) in production."
            )

        if "change_me_local_only" in self.database_url.lower():
            raise ValueError("DATABASE_URL must not use placeholder credentials in production.")

        if any(
            "localhost" in origin or "127.0.0.1" in origin for origin in self.quant_cors_origins
        ):
            raise ValueError("QUANT_CORS_ORIGINS must not allow localhost in production.")

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
