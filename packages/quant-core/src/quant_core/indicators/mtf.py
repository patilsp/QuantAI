"""Pure deterministic Multi-Timeframe (1m, 5m, 15m, 1d) trend alignment evaluator."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from quant_core.indicators.market_structure import Bar
from quant_core.indicators.moving_averages import compute_ema

TrendDirection = Literal["bullish", "bearish", "neutral", "insufficient_data"]


@dataclass(frozen=True, slots=True)
class TimeframeTrend:
    timeframe: Literal["1m", "5m", "15m", "1d"]
    direction: TrendDirection
    last_close: Decimal | None
    ema_fast: Decimal | None
    ema_slow: Decimal | None


@dataclass(frozen=True, slots=True)
class TimeframeAlignment:
    timeframes: list[TimeframeTrend]
    consensus: Literal["aligned_bullish", "aligned_bearish", "mixed", "insufficient_data"]


def _classify_timeframe(
    timeframe: Literal["1m", "5m", "15m", "1d"],
    bars: list[Bar],
    *,
    fast_period: int = 9,
    slow_period: int = 21,
) -> TimeframeTrend:
    ordered = sorted(bars, key=lambda b: b.exchange_ts)
    if not ordered:
        return TimeframeTrend(
            timeframe=timeframe,
            direction="insufficient_data",
            last_close=None,
            ema_fast=None,
            ema_slow=None,
        )

    closes = [b.close for b in ordered]
    ema_fast = compute_ema(closes, fast_period)[-1]
    ema_slow = compute_ema(closes, slow_period)[-1]
    last_close = closes[-1]

    if ema_fast is None or ema_slow is None:
        return TimeframeTrend(
            timeframe=timeframe,
            direction="insufficient_data",
            last_close=last_close,
            ema_fast=ema_fast,
            ema_slow=ema_slow,
        )

    if last_close > ema_fast > ema_slow:
        direction: TrendDirection = "bullish"
    elif last_close < ema_fast < ema_slow:
        direction = "bearish"
    else:
        direction = "neutral"

    return TimeframeTrend(
        timeframe=timeframe,
        direction=direction,
        last_close=last_close,
        ema_fast=ema_fast,
        ema_slow=ema_slow,
    )


def evaluate_mtf_alignment(
    bars_by_tf: dict[Literal["1m", "5m", "15m", "1d"], list[Bar]],
    *,
    fast_period: int = 9,
    slow_period: int = 21,
) -> TimeframeAlignment:
    """Evaluate multi-timeframe alignment across 1m, 5m, 15m, and 1d without lookahead."""
    order: tuple[Literal["1m", "5m", "15m", "1d"], ...] = ("1m", "5m", "15m", "1d")
    results = [
        _classify_timeframe(
            tf,
            bars_by_tf.get(tf, []),
            fast_period=fast_period,
            slow_period=slow_period,
        )
        for tf in order
    ]
    valid_dirs = {r.direction for r in results if r.direction != "insufficient_data"}
    if not valid_dirs:
        consensus: Literal["aligned_bullish", "aligned_bearish", "mixed", "insufficient_data"] = (
            "insufficient_data"
        )
    elif valid_dirs == {"bullish"}:
        consensus = "aligned_bullish"
    elif valid_dirs == {"bearish"}:
        consensus = "aligned_bearish"
    else:
        consensus = "mixed"

    return TimeframeAlignment(timeframes=results, consensus=consensus)
