"""Pure deterministic DataQuality & clock-skew evaluator (ADR-018).

Zero I/O, zero wall-clock calls; all timestamps are explicitly injected.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from quant_core.enums import DataQuality, FeedStatus, SessionPhase


@dataclass(frozen=True, slots=True)
class FreshnessThresholds:
    """Freshness thresholds in seconds (matching docs/00_CANONICAL_DECISIONS.md §5.4)."""

    delayed_after_seconds: float = 5.0
    stale_after_seconds: float = 15.0
    max_clock_skew_ms: int = 3000


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        raise ValueError("Naive datetime is forbidden; pass timezone-aware UTC.")
    return dt.astimezone(UTC)


def compute_clock_skew_ms(exchange_ts: datetime, received_ts: datetime) -> int:
    """Return signed (received_ts - exchange_ts) in milliseconds."""
    ex = _ensure_utc(exchange_ts)
    rx = _ensure_utc(received_ts)
    return int(round((rx - ex).total_seconds() * 1000.0))


def evaluate_data_quality(
    *,
    now_utc: datetime,
    last_received_ts: datetime | None,
    last_exchange_ts: datetime | None,
    feed_status: FeedStatus,
    session_phase: SessionPhase,
    thresholds: FreshnessThresholds | None = None,
) -> DataQuality:
    """Deterministically evaluate market DataQuality from feed state and timestamps."""
    limits = thresholds or FreshnessThresholds()
    now = _ensure_utc(now_utc)

    if feed_status in {FeedStatus.DISCONNECTED, FeedStatus.HALTED}:
        return DataQuality.STALE if last_received_ts is not None else DataQuality.UNKNOWN

    if last_received_ts is None:
        return DataQuality.UNKNOWN

    rx = _ensure_utc(last_received_ts)
    age_seconds = (now - rx).total_seconds()
    if age_seconds < -3.0:
        return DataQuality.INVALID

    if last_exchange_ts is not None:
        skew_ms = abs(compute_clock_skew_ms(last_exchange_ts, rx))
        if skew_ms > limits.max_clock_skew_ms:
            return DataQuality.DELAYED

    # Outside live open/closing session, last received tick is not degraded by idle tape
    if session_phase in {SessionPhase.CLOSED, SessionPhase.HOLIDAY}:
        return DataQuality.VALID if feed_status == FeedStatus.CONNECTED else DataQuality.STALE

    if age_seconds >= limits.stale_after_seconds:
        return DataQuality.STALE
    if age_seconds >= limits.delayed_after_seconds or feed_status in {
        FeedStatus.DEGRADED,
        FeedStatus.RECONNECTING,
    }:
        return DataQuality.DELAYED
    return DataQuality.VALID
