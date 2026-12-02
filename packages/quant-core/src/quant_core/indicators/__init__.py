"""Pure deterministic intraday indicators & market structure for Quant AI.

Architectural invariant: zero I/O, zero wall-clock calls, zero fabricated values.
Missing volume or warm-up bars strictly return `None` — never `0` or `NaN`.
"""

from quant_core.indicators.market_structure import (
    Bar,
    PreviousDayLevels,
    SwingPoint,
    compute_previous_day_levels,
    detect_swing_points,
)
from quant_core.indicators.moving_averages import compute_ema, compute_sma
from quant_core.indicators.mtf import (
    TimeframeAlignment,
    TimeframeTrend,
    evaluate_mtf_alignment,
)
from quant_core.indicators.opening_range import OpeningRangeLevels, compute_opening_range
from quant_core.indicators.volatility import compute_atr, compute_rsi
from quant_core.indicators.vwap import VwapResult, compute_session_vwap

__all__ = [
    "Bar",
    "OpeningRangeLevels",
    "PreviousDayLevels",
    "SwingPoint",
    "TimeframeAlignment",
    "TimeframeTrend",
    "VwapResult",
    "compute_atr",
    "compute_ema",
    "compute_opening_range",
    "compute_previous_day_levels",
    "compute_rsi",
    "compute_session_vwap",
    "compute_sma",
    "detect_swing_points",
    "evaluate_mtf_alignment",
]
