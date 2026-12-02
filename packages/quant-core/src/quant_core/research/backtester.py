"""Causal event-driven backtester (BUY + INTRADAY only, zero lookahead, P08-T03)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import time
from decimal import Decimal
from typing import Any

from quant_core.clock import to_ist
from quant_core.enums import ProductType, Side
from quant_core.research.costs_india import IndiaOptionsCostConfig
from quant_core.research.datasets import OptionBar
from quant_core.research.execution_sim import SimulatedTrade, simulate_round_trip_buy_trade
from quant_core.research.slippage import SlippageConfig
from quant_core.research.strategy_registry import StrategyProtocol

_SQUARE_OFF_IST = time(15, 15)


@dataclass(frozen=True, slots=True)
class BacktestResult:
    strategy_name: str
    strategy_version: str
    trades: list[SimulatedTrade]
    bars_processed: int


def run_causal_backtest(
    *,
    bars: Sequence[OptionBar],
    strategy: StrategyProtocol,
    params: dict[str, Any] | None = None,
    cost_config: IndiaOptionsCostConfig | None = None,
    slippage_config: SlippageConfig | None = None,
) -> BacktestResult:
    """Replay bars strictly causally in exchange_ts order with zero future visibility."""
    if not bars:
        return BacktestResult(
            strategy_name=strategy.metadata.name,
            strategy_version=strategy.metadata.version,
            trades=[],
            bars_processed=0,
        )

    ordered = sorted(bars, key=lambda b: b.exchange_ts)
    for bar in ordered:
        if bar.instrument not in ("NIFTY", "BANKNIFTY"):
            raise ValueError(f"Unsupported instrument in backtest: {bar.instrument}")

    merged_params = {**strategy.metadata.default_params, **(params or {})}
    if str(merged_params.get("side", "BUY")).upper() != "BUY":
        raise ValueError("Option selling/writing (SELL) is forbidden in Quant AI backtester.")
    qty = max(1, int(merged_params.get("qty", 75)))
    lots = max(1, int(merged_params.get("lots", 1)))

    trades: list[SimulatedTrade] = []
    open_entry_bar: OptionBar | None = None
    causal_buffer: list[OptionBar] = []

    for bar in ordered:
        causal_buffer.append(bar)
        ist_time = to_ist(bar.exchange_ts).time()

        # Force intraday square-off at 15:15 IST or session rollover
        if open_entry_bar is not None and (
            ist_time >= _SQUARE_OFF_IST
            or bar.exchange_ts.date() != open_entry_bar.exchange_ts.date()
        ):
            trades.append(
                simulate_round_trip_buy_trade(
                    entry_bar=open_entry_bar,
                    exit_bar=bar,
                    qty=qty,
                    lots=lots,
                    cost_config=cost_config,
                    slippage_config=slippage_config,
                    exit_reason="intraday_square_off",
                )
            )
            open_entry_bar = None
            continue

        # Pass an immutable tuple copy of causal_buffer so strategy can never mutate or peek ahead
        signal = strategy.evaluate_bar(
            causal_history=tuple(causal_buffer),
            in_position=open_entry_bar is not None,
            entry_price=open_entry_bar.close if open_entry_bar is not None else None,
            params=merged_params,
        )
        if signal.side is not Side.BUY or signal.product_type is not ProductType.INTRADAY:
            raise ValueError("Only BUY + INTRADAY signals are permitted.")

        if signal.action == "ENTER_BUY" and open_entry_bar is None and ist_time < _SQUARE_OFF_IST:
            open_entry_bar = bar
        elif signal.action == "EXIT" and open_entry_bar is not None:
            trades.append(
                simulate_round_trip_buy_trade(
                    entry_bar=open_entry_bar,
                    exit_bar=bar,
                    qty=qty,
                    lots=lots,
                    cost_config=cost_config,
                    slippage_config=slippage_config,
                    exit_reason=signal.reason or "signal_exit",
                )
            )
            open_entry_bar = None

    return BacktestResult(
        strategy_name=strategy.metadata.name,
        strategy_version=strategy.metadata.version,
        trades=trades,
        bars_processed=len(ordered),
    )
