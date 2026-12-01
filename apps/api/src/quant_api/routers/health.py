"""Health, readiness, and system info endpoints."""

import asyncio

from fastapi import APIRouter, Request, Response, status
from quant_core.clock import MarketClock, get_nse_session_phase, to_ist

from quant_api import __version__
from quant_api.cache.redis import RedisManager
from quant_api.config import Settings
from quant_api.db.session import DatabaseManager
from quant_api.schemas.health import (
    DependencyCheck,
    GovernanceSummary,
    LivenessResponse,
    ReadinessResponse,
    SystemInfoResponse,
)

router = APIRouter(tags=["system"])


@router.get("/health/live", response_model=LivenessResponse)
async def liveness(request: Request) -> LivenessResponse:
    """Process liveness probe — does not require external dependencies."""
    settings: Settings = request.app.state.settings
    clock: MarketClock = request.app.state.clock
    return LivenessResponse(
        status="ok",
        service=settings.otel_service_name,
        version=__version__,
        environment=settings.quant_env,
        timestamp_utc=clock.now_utc(),
    )


@router.get("/health/ready", response_model=ReadinessResponse)
async def readiness(request: Request, response: Response) -> ReadinessResponse:
    """Readiness probe verifying PostgreSQL and Redis connectivity concurrently."""
    settings: Settings = request.app.state.settings
    clock: MarketClock = request.app.state.clock
    db_manager: DatabaseManager = request.app.state.db_manager
    redis_manager: RedisManager = request.app.state.redis_manager

    (db_ok, db_latency, db_err), (redis_ok, redis_latency, redis_err) = await asyncio.gather(
        db_manager.ping(),
        redis_manager.ping(),
    )

    overall_ready = db_ok and redis_ok
    if not overall_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if overall_ready else "degraded",
        service=settings.otel_service_name,
        version=__version__,
        timestamp_utc=clock.now_utc(),
        dependencies={
            "postgres": DependencyCheck(
                status="up" if db_ok else "down",
                latency_ms=db_latency,
                error=db_err,
            ),
            "redis": DependencyCheck(
                status="up" if redis_ok else "down",
                latency_ms=redis_latency,
                error=redis_err,
            ),
        },
    )


@router.get("/system/info", response_model=SystemInfoResponse)
async def system_info(request: Request) -> SystemInfoResponse:
    """Non-sensitive runtime configuration, IST session status, and governance flags."""
    settings: Settings = request.app.state.settings
    clock: MarketClock = request.app.state.clock
    now_utc = clock.now_utc()
    now_ist = to_ist(now_utc)

    return SystemInfoResponse(
        app_name=settings.quant_app_name,
        version=__version__,
        environment=settings.quant_env,
        timezone=settings.quant_timezone,
        server_time_utc=now_utc,
        server_time_ist=now_ist.isoformat(),
        market_session_phase=get_nse_session_phase(now_utc),
        initial_capital_inr=settings.quant_initial_capital_inr,
        allowed_instruments=settings.quant_allowed_instruments,
        governance=GovernanceSummary(),
    )
