"""Async SQLAlchemy engine, session factory, Neon/SSL URL helper, and health probe."""

import asyncio
from collections.abc import AsyncIterator
from time import perf_counter
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from quant_api.config import Settings
from quant_api.logging import get_logger

logger = get_logger(__name__)

_PING_TIMEOUT_SECONDS = 2.0
_SSL_REQUIRED_MODES = {"require", "verify-ca", "verify-full"}


def prepare_async_database_url(raw_url: str) -> tuple[str, dict[str, Any]]:
    """Normalize PostgreSQL/Neon URLs for SQLAlchemy asyncpg.

    Converts `postgres://` or `postgresql://` to `postgresql+asyncpg://`,
    strips `sslmode`/`channel_binding` query params unsupported by asyncpg,
    and returns `(normalized_url, connect_args)`.
    """
    normalized = raw_url.strip()
    if normalized.startswith("sqlite"):
        return normalized, {}

    if normalized.startswith("postgres://"):
        normalized = "postgresql+asyncpg://" + normalized.removeprefix("postgres://")
    elif normalized.startswith("postgresql://"):
        normalized = "postgresql+asyncpg://" + normalized.removeprefix("postgresql://")

    parts = urlsplit(normalized)
    query_items = parse_qsl(parts.query, keep_blank_values=True)
    connect_args: dict[str, Any] = {}
    filtered_query: list[tuple[str, str]] = []

    for key, value in query_items:
        lower_key = key.lower()
        if lower_key == "sslmode":
            if value.lower() in _SSL_REQUIRED_MODES:
                connect_args["ssl"] = True
            continue
        if lower_key == "channel_binding":
            continue
        filtered_query.append((key, value))

    rebuilt = urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            parts.path,
            urlencode(filtered_query),
            parts.fragment,
        )
    )
    return rebuilt, connect_args


class DatabaseManager:
    """Manages the async SQLAlchemy engine lifecycle."""

    def __init__(self, database_url: str) -> None:
        async_url, connect_args = prepare_async_database_url(database_url)
        engine_kwargs: dict[str, Any] = {"pool_pre_ping": True}
        if connect_args:
            engine_kwargs["connect_args"] = connect_args
        if not async_url.startswith("sqlite"):
            engine_kwargs["pool_size"] = 5
            engine_kwargs["max_overflow"] = 10
        self._engine: AsyncEngine = create_async_engine(async_url, **engine_kwargs)
        self._session_factory = async_sessionmaker(
            self._engine,
            expire_on_commit=False,
            class_=AsyncSession,
        )

    @property
    def engine(self) -> AsyncEngine:
        return self._engine

    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self._session_factory() as session:
            yield session

    async def ping(self) -> tuple[bool, float | None, str | None]:
        """Return (is_healthy, latency_ms, sanitized_error_code)."""
        started = perf_counter()
        try:
            async with asyncio.timeout(_PING_TIMEOUT_SECONDS):
                async with self._engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
            latency_ms = round((perf_counter() - started) * 1000.0, 2)
            return True, latency_ms, None
        except Exception as exc:  # noqa: BLE001
            logger.warning("postgres_ping_failed", error_type=type(exc).__name__)
            return False, None, "postgres_unreachable"

    async def dispose(self) -> None:
        await self._engine.dispose()


def create_db_manager(settings: Settings) -> DatabaseManager:
    return DatabaseManager(settings.database_url)
