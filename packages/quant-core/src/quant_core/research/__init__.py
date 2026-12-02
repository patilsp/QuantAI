"""Pure quantitative research, backtesting, NSE costs & walk-forward engine (Phase 8)."""

from quant_core.research.backtester import BacktestResult, run_causal_backtest
from quant_core.research.costs_india import (
    IndiaOptionsCostConfig,
    TransactionCostBreakdown,
    compute_india_options_costs,
)
from quant_core.research.datasets import (
    DatasetGapError,
    DatasetIntegrityError,
    OptionBar,
    compute_file_sha256,
    load_causal_option_bars,
    verify_dataset_manifest,
)
from quant_core.research.execution_sim import SimulatedTrade, simulate_round_trip_buy_trade
from quant_core.research.metrics import PerformanceMetrics, compute_performance_metrics
from quant_core.research.slippage import SlippageConfig, apply_adverse_slippage
from quant_core.research.strategy_registry import (
    OpeningRangeBreakoutBuyStrategy,
    StrategyMetadata,
    StrategyProtocol,
    StrategyRegistry,
    StrategySignal,
    VwapMomentumBuyStrategy,
    build_default_strategy_registry,
)
from quant_core.research.walk_forward import (
    WalkForwardFold,
    WalkForwardSummary,
    run_walk_forward_validation,
)

__all__ = [
    "BacktestResult",
    "DatasetGapError",
    "DatasetIntegrityError",
    "IndiaOptionsCostConfig",
    "OpeningRangeBreakoutBuyStrategy",
    "OptionBar",
    "PerformanceMetrics",
    "SimulatedTrade",
    "SlippageConfig",
    "StrategyMetadata",
    "StrategyProtocol",
    "StrategyRegistry",
    "StrategySignal",
    "TransactionCostBreakdown",
    "VwapMomentumBuyStrategy",
    "WalkForwardFold",
    "WalkForwardSummary",
    "apply_adverse_slippage",
    "build_default_strategy_registry",
    "compute_file_sha256",
    "compute_india_options_costs",
    "compute_performance_metrics",
    "load_causal_option_bars",
    "run_causal_backtest",
    "run_walk_forward_validation",
    "simulate_round_trip_buy_trade",
    "verify_dataset_manifest",
]
