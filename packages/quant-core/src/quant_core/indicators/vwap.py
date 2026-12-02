"""Pure deterministic session VWAP with strict null-volume protection."""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from quant_core.clock import to_ist
from quant_core.indicators.market_structure import Bar

_PRICE_QUANT = Decimal("0.0001")
_THREE = Decimal("3")


@dataclass(frozen=True, slots=True)
class VwapResult:
    vwap: Decimal | None
    cumulative_volume: int | None
    reason: str | None = None


def compute_session_vwap(
    intraday_bars: list[Bar],
    *,
    session_date_ist: date,
) -> VwapResult:
    """Compute session VWAP for `session_date_ist`.

    Index spot feeds (`IDX_I`) typically carry `volume=None` or `0`.
    Never divide by zero or fabricate volume — return `vwap=None` with reason.
    """
    session_bars = sorted(
        (b for b in intraday_bars if to_ist(b.exchange_ts).date() == session_date_ist),
        key=lambda b: b.exchange_ts,
    )
    if not session_bars:
        return VwapResult(vwap=None, cumulative_volume=None, reason="no_session_bars")

    cum_pv = Decimal("0")
    cum_vol = 0
    has_any_volume = False

    for bar in session_bars:
        if bar.volume is None or bar.volume <= 0:
            continue
        has_any_volume = True
        typical_price = (bar.high + bar.low + bar.close) / _THREE
        cum_pv += typical_price * Decimal(bar.volume)
        cum_vol += bar.volume

    if not has_any_volume or cum_vol <= 0:
        return VwapResult(vwap=None, cumulative_volume=None, reason="volume_unavailable")

    vwap_val = (cum_pv / Decimal(cum_vol)).quantize(_PRICE_QUANT, rounding=ROUND_HALF_UP)
    return VwapResult(vwap=vwap_val, cumulative_volume=cum_vol, reason=None)
