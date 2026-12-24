"""Walk-forward validation engine with strict non-overlapping splits (P08-T04)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from quant_core.research.backtester import run_causal_backtest
from quant_core.research.costs_india import IndiaOptionsCostConfig
from quant_core.research.datasets import OptionBar
from quant_core.research.metrics import PerformanceMetrics, compute_performance_metrics
from quant_core.research.slippage import SlippageConfig
from quant_core.research.strategy_registry import StrategyProtocol


@dataclass(frozen=True, slots=True)
class WalkForwardFold:
    fold_index: int
    train_start_utc: datetime
    train_end_utc: datetime
    val_start_utc: datetime
    val_end_utc: datetime
    test_start_utc: datetime
    test_end_utc: datetime
    in_sample_metrics: PerformanceMetrics
    validation_metrics: PerformanceMetrics
    out_of_sample_metrics: PerformanceMetrics

    def to_dict(self) -> dict[str, Any]:
        return {
            "fold_index": self.fold_index,
            "train_start_utc": self.train_start_utc.isoformat(),
            "train_end_utc": self.train_end_utc.isoformat(),
            "val_start_utc": self.val_start_utc.isoformat(),
            "val_end_utc": self.val_end_utc.isoformat(),
            "test_start_utc": self.test_start_utc.isoformat(),
            "test_end_utc": self.test_end_utc.isoformat(),
            "in_sample": self.in_sample_metrics.to_dict(),
            "validation": self.validation_metrics.to_dict(),
            "out_of_sample": self.out_of_sample_metrics.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class WalkForwardSummary:
    folds: list[WalkForwardFold]
    avg_is_net_pnl_inr: Decimal
    avg_oos_net_pnl_inr: Decimal
    overfit_warning: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "fold_count": len(self.folds),
            "avg_is_net_pnl_inr": str(self.avg_is_net_pnl_inr),
            "avg_oos_net_pnl_inr": str(self.avg_oos_net_pnl_inr),
            "overfit_warning": self.overfit_warning,
            "folds": [f.to_dict() for f in self.folds],
        }


def run_walk_forward_validation(
    *,
    bars: Sequence[OptionBar],
    strategy: StrategyProtocol,
    params: dict[str, Any] | None = None,
    n_folds: int = 3,
    initial_capital_inr: Decimal = Decimal("100000.00"),
    cost_config: IndiaOptionsCostConfig | None = None,
    slippage_config: SlippageConfig | None = None,
) -> WalkForwardSummary:
    """Split bars into strictly non-overlapping chronological train/val/test folds."""
    if n_folds < 1 or n_folds > 10:
        raise ValueError("n_folds must be between 1 and 10.")

    ordered = sorted(bars, key=lambda b: b.exchange_ts)
    total = len(ordered)
    min_per_fold = 6  # at least 2 train, 2 val, 2 test bars
    if total < n_folds * min_per_fold:
        return WalkForwardSummary(
            folds=[],
            avg_is_net_pnl_inr=Decimal("0.00"),
            avg_oos_net_pnl_inr=Decimal("0.00"),
            overfit_warning=False,
        )

    chunk = total // n_folds
    folds: list[WalkForwardFold] = []

    for idx in range(n_folds):
        start = idx * chunk
        end = total if idx == n_folds - 1 else (idx + 1) * chunk
        segment = ordered[start:end]
        seg_len = len(segment)

        train_end_i = max(2, int(seg_len * 0.5))
        val_end_i = max(train_end_i + 1, int(seg_len * 0.75))
        if val_end_i >= seg_len:
            val_end_i = seg_len - 1

        train_bars = segment[:train_end_i]
        val_bars = segment[train_end_i:val_end_i]
        test_bars = segment[val_end_i:]
        if not train_bars or not val_bars or not test_bars:
            continue

        # Enforce strict chronological non-overlap
        if not (
            train_bars[-1].exchange_ts < val_bars[0].exchange_ts
            and val_bars[-1].exchange_ts < test_bars[0].exchange_ts
        ):
            raise ValueError(
                "Walk-forward split overlap detected; timestamps must be strictly increasing."
            )

        is_res = run_causal_backtest(
            bars=train_bars,
            strategy=strategy,
            params=params,
            cost_config=cost_config,
            slippage_config=slippage_config,
        )
        val_res = run_causal_backtest(
            bars=val_bars,
            strategy=strategy,
            params=params,
            cost_config=cost_config,
            slippage_config=slippage_config,
        )
        oos_res = run_causal_backtest(
            bars=test_bars,
            strategy=strategy,
            params=params,
            cost_config=cost_config,
            slippage_config=slippage_config,
        )

        folds.append(
            WalkForwardFold(
                fold_index=idx + 1,
                train_start_utc=train_bars[0].exchange_ts,
                train_end_utc=train_bars[-1].exchange_ts,
                val_start_utc=val_bars[0].exchange_ts,
                val_end_utc=val_bars[-1].exchange_ts,
                test_start_utc=test_bars[0].exchange_ts,
                test_end_utc=test_bars[-1].exchange_ts,
                in_sample_metrics=compute_performance_metrics(
                    trades=is_res.trades, initial_capital_inr=initial_capital_inr
                ),
                validation_metrics=compute_performance_metrics(
                    trades=val_res.trades, initial_capital_inr=initial_capital_inr
                ),
                out_of_sample_metrics=compute_performance_metrics(
                    trades=oos_res.trades, initial_capital_inr=initial_capital_inr
                ),
            )
        )

    if not folds:
        return WalkForwardSummary(
            folds=[],
            avg_is_net_pnl_inr=Decimal("0.00"),
            avg_oos_net_pnl_inr=Decimal("0.00"),
            overfit_warning=False,
        )

    avg_is = (
        sum((f.in_sample_metrics.net_pnl_inr for f in folds), Decimal("0.00")) / Decimal(len(folds))
    ).quantize(Decimal("0.01"))
    avg_oos = (
        sum((f.out_of_sample_metrics.net_pnl_inr for f in folds), Decimal("0.00"))
        / Decimal(len(folds))
    ).quantize(Decimal("0.01"))
    overfit_warning = avg_is > Decimal("0") and avg_oos < Decimal("0")

    return WalkForwardSummary(
        folds=folds,
        avg_is_net_pnl_inr=avg_is,
        avg_oos_net_pnl_inr=avg_oos,
        overfit_warning=overfit_warning,
    )
