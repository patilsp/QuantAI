"""Exact-Decimal trade execution simulator combining NSE costs & slippage (P08-T03)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal

from quant_core.research.costs_india import (
    IndiaOptionsCostConfig,
    TransactionCostBreakdown,
    compute_india_options_costs,
)
from quant_core.research.datasets import OptionBar
from quant_core.research.slippage import SlippageConfig, apply_adverse_slippage

_INR_QUANT = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class SimulatedTrade:
    instrument: Literal["NIFTY", "BANKNIFTY"]
    option_type: Literal["CE", "PE"]
    strike_price: Decimal
    expiry_date: str
    side: Literal["BUY"]
    qty: int
    entry_price: Decimal
    exit_price: Decimal
    gross_pnl_inr: Decimal
    costs_inr: Decimal
    net_pnl_inr: Decimal
    cost_breakdown: TransactionCostBreakdown
    entry_ts: datetime
    exit_ts: datetime
    exit_reason: str


def simulate_round_trip_buy_trade(
    *,
    entry_bar: OptionBar,
    exit_bar: OptionBar,
    qty: int,
    lots: int = 1,
    cost_config: IndiaOptionsCostConfig | None = None,
    slippage_config: SlippageConfig | None = None,
    exit_reason: str = "signal_exit",
) -> SimulatedTrade:
    """Simulate a BUY-to-open, SELL-to-close intraday option trade in exact Decimal."""
    if qty <= 0:
        raise ValueError("qty must be strictly positive.")
    if entry_bar.instrument not in ("NIFTY", "BANKNIFTY"):
        raise ValueError(f"Unsupported instrument: {entry_bar.instrument}")

    entry_fill = apply_adverse_slippage(
        reference_price=entry_bar.close,
        is_entry_buy=True,
        bid=entry_bar.bid,
        ask=entry_bar.ask,
        lots=lots,
        config=slippage_config,
    )
    exit_fill = apply_adverse_slippage(
        reference_price=exit_bar.close,
        is_entry_buy=False,
        bid=exit_bar.bid,
        ask=exit_bar.ask,
        lots=lots,
        config=slippage_config,
    )

    gross_pnl = ((exit_fill - entry_fill) * Decimal(qty)).quantize(_INR_QUANT)
    costs = compute_india_options_costs(
        entry_price=entry_fill,
        exit_price=exit_fill,
        qty=qty,
        config=cost_config,
    )
    net_pnl = (gross_pnl - costs.total_cost_inr).quantize(_INR_QUANT)

    return SimulatedTrade(
        instrument=entry_bar.instrument,
        option_type=entry_bar.option_type,
        strike_price=entry_bar.strike_price,
        expiry_date=entry_bar.expiry_date,
        side="BUY",
        qty=qty,
        entry_price=entry_fill,
        exit_price=exit_fill,
        gross_pnl_inr=gross_pnl,
        costs_inr=costs.total_cost_inr,
        net_pnl_inr=net_pnl,
        cost_breakdown=costs,
        entry_ts=entry_bar.exchange_ts,
        exit_ts=exit_bar.exchange_ts,
        exit_reason=exit_reason,
    )
