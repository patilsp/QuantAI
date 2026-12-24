"""Pure deterministic alert rule evaluator and cooldown dedupe key generator.

Architectural invariants:
- Zero I/O, zero wall-clock calls.
- Market-derived rules (price, technical, volatility) AUTOMATICALLY SUPPRESS
  when `data_quality != DataQuality.VALID` (ADR-018).
- Exact Decimal comparisons for price and VIX thresholds.
"""

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from quant_core.enums import AlertStatus, DataQuality

_MARKET_DERIVED_TYPES = frozenset({"price", "technical", "volatility"})


@dataclass(frozen=True, slots=True)
class AlertContext:
    data_quality: DataQuality
    spot_price: Decimal | None = None
    session_vwap: Decimal | None = None
    or_15m_state: str | None = None
    vix_spot: Decimal | None = None
    news_impact_level: str | None = None


@dataclass(frozen=True, slots=True)
class AlertEvaluation:
    triggered: bool
    status: AlertStatus | None
    reason: str


def _parse_decimal(raw: Any) -> Decimal | None:
    if raw is None:
        return None
    try:
        return Decimal(str(raw))
    except InvalidOperation:
        return None


def compute_alert_dedupe_key(
    *,
    rule_id: str,
    occurred_at_utc: datetime,
    cooldown_seconds: int,
) -> str:
    """Bucket UTC timestamp by `cooldown_seconds` for deterministic idempotency."""
    if cooldown_seconds < 60:
        raise ValueError("cooldown_seconds must be >= 60.")
    utc_dt = (
        occurred_at_utc.replace(tzinfo=UTC)
        if occurred_at_utc.tzinfo is None
        else occurred_at_utc.astimezone(UTC)
    )
    bucket = int(utc_dt.timestamp()) // cooldown_seconds
    raw = f"{rule_id}:{bucket}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:64]


def evaluate_alert_rule(
    *,
    rule_type: str,
    condition: dict[str, Any],
    context: AlertContext,
) -> AlertEvaluation:
    """Evaluate a single alert rule deterministically against current context."""
    # Freshness gate (ADR-018): never emit false market signals on stale/unknown data
    if rule_type in _MARKET_DERIVED_TYPES and context.data_quality != DataQuality.VALID:
        return AlertEvaluation(
            triggered=True,
            status=AlertStatus.SUPPRESSED,
            reason=f"suppressed_due_to_data_quality:{context.data_quality.value}",
        )

    if rule_type == "system_health":
        if context.data_quality != DataQuality.VALID:
            return AlertEvaluation(
                triggered=True,
                status=AlertStatus.FIRED,
                reason=f"feed_health_degraded:{context.data_quality.value}",
            )
        return AlertEvaluation(triggered=False, status=None, reason="feed_healthy")

    if rule_type == "price":
        threshold = _parse_decimal(condition.get("threshold"))
        operator = str(condition.get("operator", "")).lower()
        if threshold is None or context.spot_price is None:
            return AlertEvaluation(
                triggered=False, status=None, reason="missing_price_or_threshold"
            )
        if operator == "above" and context.spot_price >= threshold:
            return AlertEvaluation(
                triggered=True, status=AlertStatus.FIRED, reason="price_above_threshold"
            )
        if operator == "below" and context.spot_price <= threshold:
            return AlertEvaluation(
                triggered=True, status=AlertStatus.FIRED, reason="price_below_threshold"
            )
        return AlertEvaluation(triggered=False, status=None, reason="price_not_crossed")

    if rule_type == "volatility":
        threshold = _parse_decimal(condition.get("threshold"))
        operator = str(condition.get("operator", "above")).lower()
        if threshold is None or context.vix_spot is None:
            return AlertEvaluation(triggered=False, status=None, reason="missing_vix_or_threshold")
        if operator == "above" and context.vix_spot >= threshold:
            return AlertEvaluation(
                triggered=True, status=AlertStatus.FIRED, reason="vix_above_threshold"
            )
        if operator == "below" and context.vix_spot <= threshold:
            return AlertEvaluation(
                triggered=True, status=AlertStatus.FIRED, reason="vix_below_threshold"
            )
        return AlertEvaluation(triggered=False, status=None, reason="vix_not_crossed")

    if rule_type == "technical":
        signal = str(condition.get("signal", "")).lower()
        if signal == "or_15m_above" and context.or_15m_state == "above":
            return AlertEvaluation(
                triggered=True, status=AlertStatus.FIRED, reason="or_15m_breakout_above"
            )
        if signal == "or_15m_below" and context.or_15m_state == "below":
            return AlertEvaluation(
                triggered=True, status=AlertStatus.FIRED, reason="or_15m_breakout_below"
            )
        if (
            signal == "above_vwap"
            and context.spot_price is not None
            and context.session_vwap is not None
            and context.spot_price > context.session_vwap
        ):
            return AlertEvaluation(
                triggered=True, status=AlertStatus.FIRED, reason="spot_above_vwap"
            )
        if (
            signal == "below_vwap"
            and context.spot_price is not None
            and context.session_vwap is not None
            and context.spot_price < context.session_vwap
        ):
            return AlertEvaluation(
                triggered=True, status=AlertStatus.FIRED, reason="spot_below_vwap"
            )
        return AlertEvaluation(triggered=False, status=None, reason="technical_condition_unmet")

    if rule_type == "news":
        min_impact = str(condition.get("min_impact", "high")).lower()
        if context.news_impact_level == "high":
            return AlertEvaluation(
                triggered=True, status=AlertStatus.FIRED, reason="high_impact_news"
            )
        if min_impact == "medium" and context.news_impact_level == "medium":
            return AlertEvaluation(
                triggered=True, status=AlertStatus.FIRED, reason="medium_impact_news"
            )
        return AlertEvaluation(triggered=False, status=None, reason="news_below_threshold")

    return AlertEvaluation(triggered=False, status=None, reason="unsupported_rule_type")
