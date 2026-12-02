"""Frozen Risk Limits & RiskBlockReason definitions (ADR-004, P09-T01)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class RiskBlockReason(StrEnum):
    MANUAL_HALT = "manual_halt"
    DATA_QUALITY = "data_quality"
    MARKET_SESSION = "market_session"
    CLOCK_SKEW = "clock_skew"
    DAILY_LOSS_LIMIT = "daily_loss_limit"
    MAX_TRADES_PER_DAY = "max_trades_per_day"
    MAX_CONCURRENT_POSITIONS = "max_concurrent_positions"
    MAX_CONSECUTIVE_LOSSES = "max_consecutive_losses"
    DEPLOYMENT_CAP = "deployment_cap"
    RISK_BUDGET = "risk_budget"
    CONTRACT_LIQUIDITY = "contract_liquidity"
    UNSUPPORTED_INSTRUMENT = "unsupported_instrument"


@dataclass(frozen=True, slots=True)
class RiskLimits:
    allocated_capital_inr: Decimal = Decimal("100000.00")
    max_daily_loss_inr: Decimal = Decimal("3000.00")
    max_risk_per_trade_inr: Decimal = Decimal("1500.00")
    max_deployment_pct: Decimal = Decimal("30.00")
    max_trades_per_day: int = 5
    max_concurrent_positions: int = 2
    max_consecutive_losses: int = 3
    max_clock_skew_ms: int = 2000
    manual_halt: bool = False
