"""Exact Decimal Indian NSE intraday options-buying transaction cost model (P08-T02).

Models realistic NSE F&O options-buying round-trip charges (Dhan/discount broker profile):
- Flat brokerage per executed order (entry + exit)
- STT on sell (exit) leg of options premium turnover
- NSE exchange transaction charges on total turnover
- SEBI turnover fee on total turnover
- GST (18%) on (brokerage + exchange charges + SEBI fee)
- Stamp duty on buy (entry) leg
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

_INR_QUANT = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class IndiaOptionsCostConfig:
    brokerage_per_order_inr: Decimal = Decimal("20.00")
    stt_sell_rate: Decimal = Decimal("0.0010")          # 0.10% on sell premium value
    exchange_txn_rate: Decimal = Decimal("0.0003503")   # ~0.03503% NSE options premium
    sebi_fee_rate: Decimal = Decimal("0.000001")        # Rs 10 per crore
    gst_rate: Decimal = Decimal("0.18")                 # 18% GST
    stamp_duty_buy_rate: Decimal = Decimal("0.00003")   # 0.003% on buy side


@dataclass(frozen=True, slots=True)
class TransactionCostBreakdown:
    brokerage_inr: Decimal
    stt_inr: Decimal
    exchange_charges_inr: Decimal
    sebi_charges_inr: Decimal
    gst_inr: Decimal
    stamp_duty_inr: Decimal
    total_cost_inr: Decimal


def compute_india_options_costs(
    *,
    entry_price: Decimal,
    exit_price: Decimal,
    qty: int,
    config: IndiaOptionsCostConfig | None = None,
) -> TransactionCostBreakdown:
    """Compute itemized exact-Decimal NSE options buying round-trip transaction costs."""
    if qty <= 0:
        raise ValueError("qty must be strictly positive.")
    if entry_price <= Decimal("0") or exit_price < Decimal("0"):
        raise ValueError("entry_price must be > 0 and exit_price must be >= 0.")

    cfg = config or IndiaOptionsCostConfig()
    qty_dec = Decimal(qty)
    buy_turnover = entry_price * qty_dec
    sell_turnover = exit_price * qty_dec
    total_turnover = buy_turnover + sell_turnover

    brokerage = (cfg.brokerage_per_order_inr * Decimal("2")).quantize(_INR_QUANT)
    stt = (sell_turnover * cfg.stt_sell_rate).quantize(_INR_QUANT)
    exchange_charges = (total_turnover * cfg.exchange_txn_rate).quantize(_INR_QUANT)
    sebi_charges = (total_turnover * cfg.sebi_fee_rate).quantize(_INR_QUANT)
    gst = ((brokerage + exchange_charges + sebi_charges) * cfg.gst_rate).quantize(_INR_QUANT)
    stamp_duty = (buy_turnover * cfg.stamp_duty_buy_rate).quantize(_INR_QUANT)

    total = (brokerage + stt + exchange_charges + sebi_charges + gst + stamp_duty).quantize(
        _INR_QUANT
    )
    return TransactionCostBreakdown(
        brokerage_inr=brokerage,
        stt_inr=stt,
        exchange_charges_inr=exchange_charges,
        sebi_charges_inr=sebi_charges,
        gst_inr=gst,
        stamp_duty_inr=stamp_duty,
        total_cost_inr=total,
    )
