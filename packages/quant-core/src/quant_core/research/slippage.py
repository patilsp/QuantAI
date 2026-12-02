"""Exact Decimal bid-ask spread and volume-impact slippage model (P08-T02)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

_PRICE_QUANT = Decimal("0.0001")


@dataclass(frozen=True, slots=True)
class SlippageConfig:
    fixed_bps: Decimal = Decimal("15")  # 0.15% default adverse slippage when bid/ask absent
    use_half_spread: bool = True
    volume_impact_bps_per_lot: Decimal = Decimal("1")


def apply_adverse_slippage(
    *,
    reference_price: Decimal,
    is_entry_buy: bool,
    bid: Decimal | None = None,
    ask: Decimal | None = None,
    lots: int = 1,
    config: SlippageConfig | None = None,
) -> Decimal:
    """Compute realistic adverse execution fill price in exact Decimal.

    BUY entry fills higher (worse for buyer); SELL exit fills lower (worse for buyer).
    """
    if reference_price <= Decimal("0"):
        raise ValueError("reference_price must be strictly positive.")
    cfg = config or SlippageConfig()

    impact_rate = (cfg.volume_impact_bps_per_lot * Decimal(max(lots - 1, 0))) / Decimal("10000")
    if cfg.use_half_spread and bid is not None and ask is not None and ask >= bid > Decimal("0"):
        base_fill = ask if is_entry_buy else bid
    else:
        bps_rate = cfg.fixed_bps / Decimal("10000")
        base_fill = (
            reference_price * (Decimal("1") + bps_rate)
            if is_entry_buy
            else reference_price * (Decimal("1") - bps_rate)
        )

    adjusted = (
        base_fill * (Decimal("1") + impact_rate)
        if is_entry_buy
        else base_fill * (Decimal("1") - impact_rate)
    )
    if adjusted < Decimal("0.0500"):
        adjusted = Decimal("0.0500")
    return adjusted.quantize(_PRICE_QUANT)
