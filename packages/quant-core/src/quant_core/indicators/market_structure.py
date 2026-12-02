"""Pure market structure primitives: Bar, PDH/PDL/PDC, and deterministic swing points."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from quant_core.clock import to_ist


@dataclass(frozen=True, slots=True)
class Bar:
    """Normalized OHLCV bar in exact Decimal with UTC exchange timestamp."""

    exchange_ts: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int | None = None


@dataclass(frozen=True, slots=True)
class PreviousDayLevels:
    trade_date_ist: date
    prev_day_high: Decimal | None
    prev_day_low: Decimal | None
    prev_day_close: Decimal | None


@dataclass(frozen=True, slots=True)
class SwingPoint:
    exchange_ts: datetime
    kind: Literal["swing_high", "swing_low"]
    price: Decimal


def compute_previous_day_levels(
    daily_bars: list[Bar],
    *,
    current_trade_date_ist: date,
) -> PreviousDayLevels:
    """Compute PDH/PDL/PDC from the latest completed daily bar strictly prior to trade date."""
    prior_bars = [
        bar for bar in daily_bars if to_ist(bar.exchange_ts).date() < current_trade_date_ist
    ]
    if not prior_bars:
        return PreviousDayLevels(
            trade_date_ist=current_trade_date_ist,
            prev_day_high=None,
            prev_day_low=None,
            prev_day_close=None,
        )

    latest_prior = max(prior_bars, key=lambda b: b.exchange_ts)
    return PreviousDayLevels(
        trade_date_ist=current_trade_date_ist,
        prev_day_high=latest_prior.high,
        prev_day_low=latest_prior.low,
        prev_day_close=latest_prior.close,
    )


def detect_swing_points(bars: list[Bar], *, lookback: int = 2) -> list[SwingPoint]:
    """Detect confirmed swing highs/lows using symmetric `lookback` window (causal confirmation)."""
    if lookback < 1 or len(bars) < (2 * lookback + 1):
        return []

    ordered = sorted(bars, key=lambda b: b.exchange_ts)
    swings: list[SwingPoint] = []
    for idx in range(lookback, len(ordered) - lookback):
        center = ordered[idx]
        window = ordered[idx - lookback : idx + lookback + 1]
        is_high = all(center.high >= b.high for b in window) and any(
            center.high > b.high for b in window
        )
        is_low = all(center.low <= b.low for b in window) and any(
            center.low < b.low for b in window
        )
        if is_high:
            swings.append(
                SwingPoint(
                    exchange_ts=center.exchange_ts,
                    kind="swing_high",
                    price=center.high,
                )
            )
        if is_low:
            swings.append(
                SwingPoint(
                    exchange_ts=center.exchange_ts,
                    kind="swing_low",
                    price=center.low,
                )
            )
    return swings
