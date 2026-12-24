"""Pure OI analytics: PCR, OI walls, Max Pain, ATM strike & straddle (P07-T02).

Strictly preserves None for missing/unavailable values — never coerces NULL to 0.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

_RATIO_QUANT = Decimal("0.0001")
_PRICE_QUANT = Decimal("0.0001")


@dataclass(frozen=True, slots=True)
class OptionQuoteInput:
    strike_price: Decimal
    option_type: Literal["CE", "PE"]
    ltp: Decimal | None = None
    bid: Decimal | None = None
    ask: Decimal | None = None
    volume: int | None = None
    oi: int | None = None
    oi_change: int | None = None
    iv: Decimal | None = None
    delta: Decimal | None = None
    gamma: Decimal | None = None
    theta: Decimal | None = None
    vega: Decimal | None = None


@dataclass(frozen=True, slots=True)
class ChainAnalyticsSummary:
    atm_strike: Decimal | None
    atm_straddle_price: Decimal | None
    implied_move_pct: Decimal | None
    pcr_oi: Decimal | None
    pcr_volume: Decimal | None
    max_pain_strike: Decimal | None
    call_oi_wall: Decimal | None
    put_oi_wall: Decimal | None
    total_call_oi: int | None
    total_put_oi: int | None


def compute_atm_strike(spot_price: Decimal | None, strikes: Sequence[Decimal]) -> Decimal | None:
    if spot_price is None or spot_price <= Decimal("0") or not strikes:
        return None
    unique_strikes = sorted(set(strikes))
    return min(unique_strikes, key=lambda k: (abs(k - spot_price), k))


def compute_max_pain(quotes: Sequence[OptionQuoteInput]) -> Decimal | None:
    """Compute Max Pain strike minimizing total option-buyer intrinsic payout at expiry."""
    ce_oi: dict[Decimal, int] = {}
    pe_oi: dict[Decimal, int] = {}
    strikes_set: set[Decimal] = set()

    for q in quotes:
        strikes_set.add(q.strike_price)
        if q.oi is not None and q.oi >= 0:
            if q.option_type == "CE":
                ce_oi[q.strike_price] = ce_oi.get(q.strike_price, 0) + q.oi
            else:
                pe_oi[q.strike_price] = pe_oi.get(q.strike_price, 0) + q.oi

    if not strikes_set or (not ce_oi and not pe_oi):
        return None

    sorted_strikes = sorted(strikes_set)
    best_strike: Decimal | None = None
    best_payout: Decimal | None = None

    for candidate in sorted_strikes:
        payout = Decimal("0")
        for strike, oi in ce_oi.items():
            if candidate > strike:
                payout += (candidate - strike) * Decimal(oi)
        for strike, oi in pe_oi.items():
            if candidate < strike:
                payout += (strike - candidate) * Decimal(oi)
        if best_payout is None or payout < best_payout:
            best_payout = payout
            best_strike = candidate

    return best_strike


def compute_chain_analytics(
    *,
    spot_price: Decimal | None,
    quotes: Sequence[OptionQuoteInput],
) -> ChainAnalyticsSummary:
    if not quotes:
        return ChainAnalyticsSummary(
            atm_strike=None,
            atm_straddle_price=None,
            implied_move_pct=None,
            pcr_oi=None,
            pcr_volume=None,
            max_pain_strike=None,
            call_oi_wall=None,
            put_oi_wall=None,
            total_call_oi=None,
            total_put_oi=None,
        )

    strikes = [q.strike_price for q in quotes]
    atm_strike = compute_atm_strike(spot_price, strikes)

    ce_oi_vals = [q.oi for q in quotes if q.option_type == "CE" and q.oi is not None]
    pe_oi_vals = [q.oi for q in quotes if q.option_type == "PE" and q.oi is not None]
    total_call_oi = sum(ce_oi_vals) if ce_oi_vals else None
    total_put_oi = sum(pe_oi_vals) if pe_oi_vals else None

    pcr_oi: Decimal | None = None
    if total_call_oi is not None and total_call_oi > 0 and total_put_oi is not None:
        pcr_oi = (Decimal(total_put_oi) / Decimal(total_call_oi)).quantize(_RATIO_QUANT)

    ce_vol_vals = [q.volume for q in quotes if q.option_type == "CE" and q.volume is not None]
    pe_vol_vals = [q.volume for q in quotes if q.option_type == "PE" and q.volume is not None]
    pcr_volume: Decimal | None = None
    if ce_vol_vals and pe_vol_vals and sum(ce_vol_vals) > 0:
        pcr_volume = (Decimal(sum(pe_vol_vals)) / Decimal(sum(ce_vol_vals))).quantize(_RATIO_QUANT)

    ce_with_oi = [q for q in quotes if q.option_type == "CE" and q.oi is not None and q.oi > 0]
    pe_with_oi = [q for q in quotes if q.option_type == "PE" and q.oi is not None and q.oi > 0]
    call_oi_wall = max(ce_with_oi, key=lambda q: q.oi or 0).strike_price if ce_with_oi else None
    put_oi_wall = max(pe_with_oi, key=lambda q: q.oi or 0).strike_price if pe_with_oi else None

    atm_straddle: Decimal | None = None
    implied_move_pct: Decimal | None = None
    if atm_strike is not None:
        atm_ce = next(
            (q.ltp for q in quotes if q.strike_price == atm_strike and q.option_type == "CE"),
            None,
        )
        atm_pe = next(
            (q.ltp for q in quotes if q.strike_price == atm_strike and q.option_type == "PE"),
            None,
        )
        if (
            atm_ce is not None
            and atm_pe is not None
            and atm_ce > Decimal("0")
            and atm_pe > Decimal("0")
        ):
            atm_straddle = (atm_ce + atm_pe).quantize(_PRICE_QUANT)
            if spot_price is not None and spot_price > Decimal("0"):
                implied_move_pct = ((atm_straddle / spot_price) * Decimal("100")).quantize(
                    _RATIO_QUANT
                )

    return ChainAnalyticsSummary(
        atm_strike=atm_strike,
        atm_straddle_price=atm_straddle,
        implied_move_pct=implied_move_pct,
        pcr_oi=pcr_oi,
        pcr_volume=pcr_volume,
        max_pain_strike=compute_max_pain(quotes),
        call_oi_wall=call_oi_wall,
        put_oi_wall=put_oi_wall,
        total_call_oi=total_call_oi,
        total_put_oi=total_put_oi,
    )
