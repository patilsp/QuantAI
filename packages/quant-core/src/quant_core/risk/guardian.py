"""Deterministic Risk Guardian (ADR-004, P09-T01).

Pure Python — zero I/O, zero LLM involvement. Evaluates every proposed paper
entry against all frozen risk rules. No strategy, UI, or LLM can bypass a
'blocked' decision.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from decimal import Decimal
from typing import Literal

from quant_core.clock import get_nse_session_phase, to_ist
from quant_core.enums import DataQuality, SessionPhase
from quant_core.risk.limits import RiskBlockReason, RiskLimits

_INTRADAY_CUTOFF_IST = time(15, 15)


@dataclass(frozen=True, slots=True)
class RiskEvaluationInput:
    instrument: str
    qty: int
    entry_price: Decimal
    stop_loss_price: Decimal | None
    data_quality: DataQuality
    now_utc: datetime
    clock_skew_ms: int
    realized_pnl_today_inr: Decimal
    trades_taken_today: int
    open_positions_count: int
    consecutive_losses: int
    currently_deployed_inr: Decimal
    contract_is_liquid: bool


@dataclass(frozen=True, slots=True)
class RiskGateResult:
    decision: Literal["allowed", "blocked"]
    reasons: tuple[RiskBlockReason, ...]
    proposed_deployment_inr: Decimal
    proposed_risk_inr: Decimal

    @property
    def is_allowed(self) -> bool:
        return self.decision == "allowed"


def evaluate_risk_gate(
    *,
    request: RiskEvaluationInput,
    limits: RiskLimits,
) -> RiskGateResult:
    """Evaluate all deterministic Risk Guardian checks and return allowed | blocked."""
    reasons: list[RiskBlockReason] = []

    if limits.manual_halt:
        reasons.append(RiskBlockReason.MANUAL_HALT)

    if request.instrument.upper() not in ("NIFTY", "BANKNIFTY"):
        reasons.append(RiskBlockReason.UNSUPPORTED_INSTRUMENT)

    if request.data_quality is not DataQuality.VALID:
        reasons.append(RiskBlockReason.DATA_QUALITY)

    session_phase = get_nse_session_phase(request.now_utc)
    ist_time = to_ist(request.now_utc).time()
    if session_phase is not SessionPhase.OPEN or ist_time >= _INTRADAY_CUTOFF_IST:
        reasons.append(RiskBlockReason.MARKET_SESSION)

    if abs(request.clock_skew_ms) > limits.max_clock_skew_ms:
        reasons.append(RiskBlockReason.CLOCK_SKEW)

    if request.realized_pnl_today_inr <= -limits.max_daily_loss_inr:
        reasons.append(RiskBlockReason.DAILY_LOSS_LIMIT)

    if request.trades_taken_today >= limits.max_trades_per_day:
        reasons.append(RiskBlockReason.MAX_TRADES_PER_DAY)

    if request.open_positions_count >= limits.max_concurrent_positions:
        reasons.append(RiskBlockReason.MAX_CONCURRENT_POSITIONS)

    if request.consecutive_losses >= limits.max_consecutive_losses:
        reasons.append(RiskBlockReason.MAX_CONSECUTIVE_LOSSES)

    if not request.contract_is_liquid:
        reasons.append(RiskBlockReason.CONTRACT_LIQUIDITY)

    proposed_deployment = (request.entry_price * Decimal(max(request.qty, 0))).quantize(
        Decimal("0.01")
    )
    max_deploy_inr = (
        limits.allocated_capital_inr * limits.max_deployment_pct
    ) / Decimal("100")
    if request.currently_deployed_inr + proposed_deployment > max_deploy_inr:
        reasons.append(RiskBlockReason.DEPLOYMENT_CAP)

    if request.stop_loss_price is not None and request.stop_loss_price < request.entry_price:
        per_unit_risk = request.entry_price - request.stop_loss_price
    else:
        per_unit_risk = request.entry_price
    proposed_risk = (per_unit_risk * Decimal(max(request.qty, 0))).quantize(Decimal("0.01"))
    if proposed_risk > limits.max_risk_per_trade_inr:
        reasons.append(RiskBlockReason.RISK_BUDGET)

    decision: Literal["allowed", "blocked"] = "allowed" if not reasons else "blocked"
    return RiskGateResult(
        decision=decision,
        reasons=tuple(reasons),
        proposed_deployment_inr=proposed_deployment,
        proposed_risk_inr=proposed_risk,
    )
