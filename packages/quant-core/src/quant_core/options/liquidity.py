"""Bid-ask spread and liquidity screening for intraday option buying (P07-T02).

Missing or zero bid/ask yields spread_pct=None and is_liquid=False.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

_PCT_QUANT = Decimal("0.0001")


@dataclass(frozen=True, slots=True)
class LiquidityPolicy:
    max_spread_pct: Decimal = Decimal("2.5000")
    min_oi: int = 10_000
    min_volume: int = 500
    min_ltp: Decimal = Decimal("5.0000")


def compute_bid_ask_spread_pct(
    *, bid: Decimal | None, ask: Decimal | None
) -> Decimal | None:
    """Compute (ask - bid) / mid * 100. Returns None if bid/ask is missing, <= 0, or inverted."""
    if bid is None or ask is None or bid <= Decimal("0") or ask <= Decimal("0"):
        return None
    if ask < bid:
        return None
    mid = (bid + ask) / Decimal("2")
    if mid <= Decimal("0"):
        return None
    return (((ask - bid) / mid) * Decimal("100")).quantize(_PCT_QUANT)


def is_contract_liquid(
    *,
    ltp: Decimal | None,
    bid: Decimal | None,
    ask: Decimal | None,
    volume: int | None,
    oi: int | None,
    policy: LiquidityPolicy | None = None,
) -> tuple[bool, Decimal | None, list[str]]:
    """Evaluate contract liquidity for intraday option buying.

    Returns (is_liquid, spread_pct, rejection_reasons).
    """
    cfg = policy or LiquidityPolicy()
    reasons: list[str] = []
    spread_pct = compute_bid_ask_spread_pct(bid=bid, ask=ask)

    if ltp is None or ltp < cfg.min_ltp:
        reasons.append("ltp_below_min_or_missing")
    if spread_pct is None:
        reasons.append("missing_or_invalid_bid_ask")
    elif spread_pct > cfg.max_spread_pct:
        reasons.append("spread_exceeds_cap")
    if oi is None or oi < cfg.min_oi:
        reasons.append("oi_below_min_or_missing")
    if volume is None or volume < cfg.min_volume:
        reasons.append("volume_below_min_or_missing")

    return (len(reasons) == 0), spread_pct, reasons
