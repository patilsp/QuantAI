"""Exact-Decimal intraday options-buying position sizing (P09-T01)."""

from __future__ import annotations

from decimal import Decimal

from quant_core.risk.limits import RiskLimits


def compute_max_buy_quantity(
    *,
    entry_price: Decimal,
    stop_loss_price: Decimal | None,
    lot_size: int,
    limits: RiskLimits,
) -> int:
    """Compute maximum integer quantity (multiple of lot_size) respecting risk & deployment caps."""
    if entry_price <= Decimal("0") or lot_size <= 0:
        return 0

    max_deploy_inr = (
        limits.allocated_capital_inr * limits.max_deployment_pct
    ) / Decimal("100")
    max_qty_by_deploy = int(max_deploy_inr // entry_price)

    if stop_loss_price is not None and stop_loss_price < entry_price:
        per_unit_risk = entry_price - stop_loss_price
        max_qty_by_risk = int(limits.max_risk_per_trade_inr // per_unit_risk)
    else:
        # Full premium at risk if no stop-loss provided
        max_qty_by_risk = int(limits.max_risk_per_trade_inr // entry_price)

    raw_qty = min(max_qty_by_deploy, max_qty_by_risk)
    if raw_qty < lot_size:
        return 0
    return (raw_qty // lot_size) * lot_size
