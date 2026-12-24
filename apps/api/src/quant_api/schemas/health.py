"""Health, readiness, and system metadata response schemas."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from quant_core.enums import Instrument, ProductType, SessionPhase, Side


class DependencyCheck(BaseModel):
    status: Literal["up", "down"]
    latency_ms: float | None = None
    error: str | None = None


class LivenessResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str
    environment: str
    timestamp_utc: datetime


class ReadinessResponse(BaseModel):
    status: Literal["ready", "degraded"]
    service: str
    version: str
    timestamp_utc: datetime
    dependencies: dict[str, DependencyCheck]


class GovernanceSummary(BaseModel):
    live_trading_enabled: Literal[False] = False
    order_placement_available: Literal[False] = False
    public_registration_enabled: Literal[False] = False
    execution_mode: Literal["manual_only"] = "manual_only"
    allowed_side: Side = Side.BUY
    allowed_product_type: ProductType = ProductType.INTRADAY
    broker: Literal["DhanHQ API v2 (read-only planned)"] = "DhanHQ API v2 (read-only planned)"


class SystemInfoResponse(BaseModel):
    app_name: str
    version: str
    environment: str
    timezone: str
    server_time_utc: datetime
    server_time_ist: str
    market_session_phase: SessionPhase
    initial_capital_inr: Decimal
    allowed_instruments: list[Instrument]
    governance: GovernanceSummary
