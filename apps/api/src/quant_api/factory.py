"""FastAPI application factory for Quant AI (side-effect-free on import)."""

import re
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from uuid6 import uuid7

from quant_api import __version__
from quant_api.auth.rate_limit import LoginRateLimiter
from quant_api.cache.redis import RedisManager, create_redis_manager
from quant_api.config import Settings, get_settings
from quant_api.db.session import DatabaseManager, create_db_manager
from quant_api.errors import register_exception_handlers
from quant_api.logging import configure_logging, get_logger
from quant_api.routers.v1 import api_v1_router
from quant_api.telemetry import configure_telemetry
from quant_core.clock import MarketClock, SystemClock

logger = get_logger(__name__)

_SAFE_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def sanitize_request_id(raw_value: str | None) -> str:
    """Accept safe client request IDs up to 64 chars; otherwise generate a UUIDv7."""
    if raw_value and _SAFE_REQUEST_ID_RE.fullmatch(raw_value):
        return raw_value
    return str(uuid7())


def create_app(
    *,
    settings: Settings | None = None,
    db_manager: DatabaseManager | None = None,
    redis_manager: RedisManager | None = None,
    clock: MarketClock | None = None,
) -> FastAPI:
    """Create and configure a FastAPI instance with injectable dependencies."""
    active_settings = settings or get_settings()
    configure_logging(
        log_level=active_settings.quant_log_level,
        log_format=active_settings.quant_log_format,
    )
    configure_telemetry(active_settings)

    active_db = db_manager or create_db_manager(active_settings)
    active_redis = redis_manager or create_redis_manager(active_settings)
    active_clock: MarketClock = clock or SystemClock()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "quant_api_starting",
            version=__version__,
            environment=active_settings.quant_env,
        )
        yield
        await active_redis.close()
        await active_db.dispose()
        logger.info("quant_api_stopped")

    app = FastAPI(
        title=active_settings.quant_app_name,
        version=__version__,
        docs_url="/api/docs" if active_settings.quant_env != "production" else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    app.state.settings = active_settings
    app.state.db_manager = active_db
    app.state.redis_manager = active_redis
    app.state.clock = active_clock
    app.state.login_rate_limiter = LoginRateLimiter()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.quant_cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = sanitize_request_id(request.headers.get("X-Request-Id"))
        request.state.request_id = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            method=request.method,
            path=request.url.path,
        )
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        return response

    register_exception_handlers(app)
    app.include_router(api_v1_router)

    return app
