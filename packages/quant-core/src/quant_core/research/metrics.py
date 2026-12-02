"""Exact-Decimal backtest performance metrics calculator (P08-T04)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from quant_core.research.execution_sim import SimulatedTrade

_INR_QUANT = Decimal("0.01")
_PCT_QUANT = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class PerformanceMetrics:
    total_trades: int
    winning_trades: int
    losing_trades: int
    gross_pnl_inr: Decimal
    total_costs_inr: Decimal
    net_pnl_inr: Decimal
    win_rate_pct: Decimal | None
    profit_factor: Decimal | None
    expectancy_inr: Decimal | None
    max_drawdown_inr: Decimal
    max_drawdown_pct: Decimal | None
    cost_drag_pct: Decimal | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_trades": self.total_trades,
            "winning_trades": self.winning_trades,
            "losing_trades": self.losing_trades,
            "gross_pnl_inr": str(self.gross_pnl_inr),
            "total_costs_inr": str(self.total_costs_inr),
            "net_pnl_inr": str(self.net_pnl_inr),
            "win_rate_pct": str(self.win_rate_pct) if self.win_rate_pct is not None else None,
            "profit_factor": str(self.profit_factor) if self.profit_factor is not None else None,
            "expectancy_inr": (
                str(self.expectancy_inr) if self.expectancy_inr is not None else None
            ),
            "max_drawdown_inr": str(self.max_drawdown_inr),
            "max_drawdown_pct": (
                str(self.max_drawdown_pct) if self.max_drawdown_pct is not None else None
            ),
            "cost_drag_pct": str(self.cost_drag_pct) if self.cost_drag_pct is not None else None,
        }


def compute_performance_metrics(
    *,
    trades: Sequence[SimulatedTrade],
    initial_capital_inr: Decimal = Decimal("100000.00"),
) -> PerformanceMetrics:
    if not trades:
        return PerformanceMetrics(
            total_trades=0,
            winning_trades=0,
            losing_trades=0,
            gross_pnl_inr=Decimal("0.00"),
            total_costs_inr=Decimal("0.00"),
            net_pnl_inr=Decimal("0.00"),
            win_rate_pct=None,
            profit_factor=None,
            expectancy_inr=None,
            max_drawdown_inr=Decimal("0.00"),
            max_drawdown_pct=Decimal("0.00"),
            cost_drag_pct=None,
        )

    gross_pnl = sum((t.gross_pnl_inr for t in trades), Decimal("0.00")).quantize(_INR_QUANT)
    total_costs = sum((t.costs_inr for t in trades), Decimal("0.00")).quantize(_INR_QUANT)
    net_pnl = sum((t.net_pnl_inr for t in trades), Decimal("0.00")).quantize(_INR_QUANT)

    wins = [t for t in trades if t.net_pnl_inr > Decimal("0")]
    losses = [t for t in trades if t.net_pnl_inr <= Decimal("0")]
    win_rate = ((Decimal(len(wins)) / Decimal(len(trades))) * Decimal("100")).quantize(_PCT_QUANT)

    gross_wins = sum((t.net_pnl_inr for t in wins), Decimal("0.00"))
    gross_losses = abs(sum((t.net_pnl_inr for t in losses), Decimal("0.00")))
    profit_factor = (
        (gross_wins / gross_losses).quantize(Decimal("0.01"))
        if gross_losses > Decimal("0")
        else None
    )

    expectancy = (net_pnl / Decimal(len(trades))).quantize(_INR_QUANT)

    # Exact equity curve drawdown
    equity = initial_capital_inr
    peak = initial_capital_inr
    max_dd_inr = Decimal("0.00")
    max_dd_pct = Decimal("0.00")
    for t in trades:
        equity += t.net_pnl_inr
        if equity > peak:
            peak = equity
        dd_inr = peak - equity
        if dd_inr > max_dd_inr:
            max_dd_inr = dd_inr
        if peak > Decimal("0"):
            dd_pct = (dd_inr / peak) * Decimal("100")
            if dd_pct > max_dd_pct:
                max_dd_pct = dd_pct

    cost_drag_pct = (
        ((total_costs / abs(gross_pnl)) * Decimal("100")).quantize(_PCT_QUANT)
        if gross_pnl != Decimal("0")
        else None
    )

    return PerformanceMetrics(
        total_trades=len(trades),
        winning_trades=len(wins),
        losing_trades=len(losses),
        gross_pnl_inr=gross_pnl,
        total_costs_inr=total_costs,
        net_pnl_inr=net_pnl,
        win_rate_pct=win_rate,
        profit_factor=profit_factor,
        expectancy_inr=expectancy,
        max_drawdown_inr=max_dd_inr.quantize(_INR_QUANT),
        max_drawdown_pct=max_dd_pct.quantize(_PCT_QUANT),
        cost_drag_pct=cost_drag_pct,
    )
