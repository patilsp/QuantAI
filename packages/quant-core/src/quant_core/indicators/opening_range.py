"""Pure NSE Opening Range (15m and 30m from 09:15 IST) calculator."""

from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal
from typing import Literal

from quant_core.clock import to_ist
from quant_core.indicators.market_structure import Bar

_OPEN_TIME = time(9, 15)
_OR15_END = time(9, 30)
_OR30_END = time(9, 45)


@dataclass(frozen=True, slots=True)
class OpeningRangeLevels:
    session_date_ist: date
    or_15m_high: Decimal | None
    or_15m_low: Decimal | None
    or_30m_high: Decimal | None
    or_30m_low: Decimal | None
    breakout_state_15m: Literal["above", "below", "inside", "unknown"]


def compute_opening_range(
    intraday_bars: list[Bar],
    *,
    session_date_ist: date,
) -> OpeningRangeLevels:
    """Compute 15-minute (09:15–09:30 IST) and 30-minute (09:15–09:45 IST) opening ranges."""
    session_bars = sorted(
        (b for b in intraday_bars if to_ist(b.exchange_ts).date() == session_date_ist),
        key=lambda b: b.exchange_ts,
    )
    if not session_bars:
        return OpeningRangeLevels(
            session_date_ist=session_date_ist,
            or_15m_high=None,
            or_15m_low=None,
            or_30m_high=None,
            or_30m_low=None,
            breakout_state_15m="unknown",
        )

    bars_15m = [
        b for b in session_bars if _OPEN_TIME <= to_ist(b.exchange_ts).time() < _OR15_END
    ]
    bars_30m = [
        b for b in session_bars if _OPEN_TIME <= to_ist(b.exchange_ts).time() < _OR30_END
    ]

    or_15m_high = max((b.high for b in bars_15m), default=None)
    or_15m_low = min((b.low for b in bars_15m), default=None)
    or_30m_high = max((b.high for b in bars_30m), default=None)
    or_30m_low = min((b.low for b in bars_30m), default=None)

    latest_close = session_bars[-1].close
    state: Literal["above", "below", "inside", "unknown"] = "unknown"
    if or_15m_high is not None and or_15m_low is not None:
        if latest_close > or_15m_high:
            state = "above"
        elif latest_close < or_15m_low:
            state = "below"
        else:
            state = "inside"

    return OpeningRangeLevels(
        session_date_ist=session_date_ist,
        or_15m_high=or_15m_high,
        or_15m_low=or_15m_low,
        or_30m_high=or_30m_high,
        or_30m_low=or_30m_low,
        breakout_state_15m=state,
    )
