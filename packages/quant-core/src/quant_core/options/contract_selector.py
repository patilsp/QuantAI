"""Deterministic intraday options-buying (CE/PE BUY) contract selector (P07-T02).

Strictly buy-side intraday only:
- Filters out illiquid or wide-spread strikes deterministically.
- Selects ATM / near-ITM / near-OTM strikes within configurable |delta| bands.
- Never recommends option selling/writing.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from quant_core.options.liquidity import LiquidityPolicy, is_contract_liquid
from quant_core.options.oi_analytics import OptionQuoteInput


@dataclass(frozen=True, slots=True)
class BuyCandidate:
    strike_price: Decimal
    option_type: Literal["CE", "PE"]
    moneyness_bucket: Literal["near_itm", "atm", "near_otm"]
    ltp: Decimal
    spread_pct: Decimal
    oi: int
    volume: int
    iv: Decimal | None
    delta: Decimal | None
    score: Decimal


def select_buy_candidates(
    *,
    spot_price: Decimal | None,
    option_type: Literal["CE", "PE"],
    quotes: Sequence[OptionQuoteInput],
    min_abs_delta: Decimal = Decimal("0.30"),
    max_abs_delta: Decimal = Decimal("0.70"),
    liquidity_policy: LiquidityPolicy | None = None,
    limit: int = 5,
) -> list[BuyCandidate]:
    """Rank liquid intraday BUY candidates for CE or PE within target delta band."""
    if spot_price is None or spot_price <= Decimal("0") or not quotes:
        return []

    candidates: list[BuyCandidate] = []
    for q in quotes:
        if q.option_type != option_type:
            continue
        liquid, spread_pct, _reasons = is_contract_liquid(
            ltp=q.ltp,
            bid=q.bid,
            ask=q.ask,
            volume=q.volume,
            oi=q.oi,
            policy=liquidity_policy,
        )
        if not liquid or q.ltp is None or spread_pct is None or q.oi is None or q.volume is None:
            continue

        if q.delta is not None:
            abs_delta = abs(q.delta)
            if abs_delta < min_abs_delta or abs_delta > max_abs_delta:
                continue
            delta_distance = abs(abs_delta - Decimal("0.50"))
        else:
            # Fallback to moneyness distance if delta unavailable, capped within +-2.5% of spot
            moneyness_pct = abs(q.strike_price - spot_price) / spot_price
            if moneyness_pct > Decimal("0.025"):
                continue
            delta_distance = moneyness_pct * Decimal("10")

        # Classify moneyness
        rel_diff = (q.strike_price - spot_price) / spot_price
        if abs(rel_diff) <= Decimal("0.003"):
            bucket: Literal["near_itm", "atm", "near_otm"] = "atm"
        elif (option_type == "CE" and q.strike_price < spot_price) or (
            option_type == "PE" and q.strike_price > spot_price
        ):
            bucket = "near_itm"
        else:
            bucket = "near_otm"

        # Higher score = tighter spread + closer to 0.50 delta + deeper liquidity
        spread_penalty = spread_pct * Decimal("10")
        delta_penalty = delta_distance * Decimal("40")
        score = (Decimal("100") - spread_penalty - delta_penalty).quantize(Decimal("0.01"))

        candidates.append(
            BuyCandidate(
                strike_price=q.strike_price,
                option_type=option_type,
                moneyness_bucket=bucket,
                ltp=q.ltp,
                spread_pct=spread_pct,
                oi=q.oi,
                volume=q.volume,
                iv=q.iv,
                delta=q.delta,
                score=score,
            )
        )

    candidates.sort(key=lambda c: (-c.score, c.spread_pct, -c.oi))
    return candidates[:limit]
