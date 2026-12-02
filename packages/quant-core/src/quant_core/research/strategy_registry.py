"""Reviewed, version-controlled Strategy Registry (BUY + INTRADAY only, P08-T03).

Security guarantee:
- Zero eval()/exec() of arbitrary user code.
- Enforces Side.BUY, ProductType.INTRADAY, and NIFTY/BANKNIFTY instruments only.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal, Protocol

from quant_core.enums import ProductType, Side
from quant_core.research.datasets import OptionBar


@dataclass(frozen=True, slots=True)
class StrategySignal:
    action: Literal["ENTER_BUY", "EXIT", "HOLD"]
    side: Side = Side.BUY
    product_type: ProductType = ProductType.INTRADAY
    reason: str = ""


@dataclass(frozen=True, slots=True)
class StrategyMetadata:
    name: str
    version: str
    description: str
    allowed_instruments: tuple[str, ...]
    default_params: dict[str, Any]


class StrategyProtocol(Protocol):
    metadata: StrategyMetadata

    def evaluate_bar(
        self,
        *,
        causal_history: Sequence[OptionBar],
        in_position: bool,
        entry_price: Decimal | None,
        params: dict[str, Any],
    ) -> StrategySignal: ...


class VwapMomentumBuyStrategy:
    """Intraday CE/PE option buying on VWAP/SMA momentum confirmation."""

    metadata = StrategyMetadata(
        name="vwap_momentum_buy",
        version="1.0.0",
        description=(
            "Enters BUY INTRADAY when option premium closes above VWAP (or short SMA) "
            "with positive bar momentum; exits on stop-loss, target, or VWAP break."
        ),
        allowed_instruments=("NIFTY", "BANKNIFTY"),
        default_params={
            "lookback_bars": 3,
            "stop_loss_pct": 15.0,
            "target_pct": 25.0,
            "qty": 75,
        },
    )

    def evaluate_bar(
        self,
        *,
        causal_history: Sequence[OptionBar],
        in_position: bool,
        entry_price: Decimal | None,
        params: dict[str, Any],
    ) -> StrategySignal:
        current = causal_history[-1]
        lookback = max(2, int(params.get("lookback_bars", 3)))
        sl_pct = Decimal(str(params.get("stop_loss_pct", 15.0))) / Decimal("100")
        tgt_pct = Decimal(str(params.get("target_pct", 25.0))) / Decimal("100")

        if in_position and entry_price is not None:
            if current.close <= entry_price * (Decimal("1") - sl_pct):
                return StrategySignal(action="EXIT", reason="stop_loss_hit")
            if current.close >= entry_price * (Decimal("1") + tgt_pct):
                return StrategySignal(action="EXIT", reason="target_hit")
            if current.vwap is not None and current.close < current.vwap:
                return StrategySignal(action="EXIT", reason="closed_below_vwap")
            return StrategySignal(action="HOLD")

        if len(causal_history) < lookback:
            return StrategySignal(action="HOLD")

        recent = causal_history[-lookback:]
        anchor = current.vwap
        if anchor is None:
            anchor = sum((b.close for b in recent), Decimal("0")) / Decimal(len(recent))

        prev = causal_history[-2]
        if current.close > anchor and current.close > prev.close:
            return StrategySignal(action="ENTER_BUY", reason="vwap_momentum_breakout")
        return StrategySignal(action="HOLD")


class OpeningRangeBreakoutBuyStrategy:
    """Intraday CE/PE option buying on Opening Range High breakout."""

    metadata = StrategyMetadata(
        name="orb_breakout_buy",
        version="1.0.0",
        description=(
            "Computes the first N bars of each session as Opening Range and enters "
            "BUY INTRADAY when option premium breaks above Opening Range High."
        ),
        allowed_instruments=("NIFTY", "BANKNIFTY"),
        default_params={
            "opening_bars": 3,
            "stop_loss_pct": 18.0,
            "target_pct": 30.0,
            "qty": 75,
        },
    )

    def evaluate_bar(
        self,
        *,
        causal_history: Sequence[OptionBar],
        in_position: bool,
        entry_price: Decimal | None,
        params: dict[str, Any],
    ) -> StrategySignal:
        current = causal_history[-1]
        opening_bars = max(1, int(params.get("opening_bars", 3)))
        sl_pct = Decimal(str(params.get("stop_loss_pct", 18.0))) / Decimal("100")
        tgt_pct = Decimal(str(params.get("target_pct", 30.0))) / Decimal("100")

        if in_position and entry_price is not None:
            if current.close <= entry_price * (Decimal("1") - sl_pct):
                return StrategySignal(action="EXIT", reason="stop_loss_hit")
            if current.close >= entry_price * (Decimal("1") + tgt_pct):
                return StrategySignal(action="EXIT", reason="target_hit")
            return StrategySignal(action="HOLD")

        same_day = [b for b in causal_history if b.exchange_ts.date() == current.exchange_ts.date()]
        if len(same_day) <= opening_bars:
            return StrategySignal(action="HOLD")

        or_high = max(b.high for b in same_day[:opening_bars])
        if current.close > or_high:
            return StrategySignal(action="ENTER_BUY", reason="opening_range_high_breakout")
        return StrategySignal(action="HOLD")


class StrategyRegistry:
    """Registry of reviewed, version-controlled intraday option-buying strategies."""

    def __init__(self) -> None:
        self._strategies: dict[str, StrategyProtocol] = {}

    def register(self, strategy: StrategyProtocol) -> None:
        for inst in strategy.metadata.allowed_instruments:
            if inst not in ("NIFTY", "BANKNIFTY"):
                raise ValueError(f"Unsupported strategy instrument '{inst}'.")
        self._strategies[strategy.metadata.name] = strategy

    def get(self, name: str) -> StrategyProtocol:
        if name not in self._strategies:
            raise KeyError(f"Strategy '{name}' is not registered.")
        return self._strategies[name]

    def list_metadata(self) -> list[StrategyMetadata]:
        return [s.metadata for s in self._strategies.values()]


def build_default_strategy_registry() -> StrategyRegistry:
    registry = StrategyRegistry()
    registry.register(VwapMomentumBuyStrategy())
    registry.register(OpeningRangeBreakoutBuyStrategy())
    return registry
