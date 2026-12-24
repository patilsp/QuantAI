"""Phase 8 Quantitative Research service layer.

Executes strictly reviewed StrategyRegistry strategies against SHA-256 verified
immutable Parquet datasets with exact-Decimal NSE costs & walk-forward splits.
"""

from __future__ import annotations

import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

import polars as pl
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.db.base import utc_now
from quant_api.db.models import BacktestTrade, ResearchDataset, ResearchExperiment
from quant_api.errors import AppError
from quant_core.research import (
    DatasetGapError,
    DatasetIntegrityError,
    IndiaOptionsCostConfig,
    SlippageConfig,
    build_default_strategy_registry,
    compute_file_sha256,
    compute_performance_metrics,
    load_causal_option_bars,
    run_causal_backtest,
    run_walk_forward_validation,
)


def _default_cost_model_dict(cfg: IndiaOptionsCostConfig) -> dict[str, str]:
    return {
        "brokerage_per_order_inr": str(cfg.brokerage_per_order_inr),
        "stt_sell_rate": str(cfg.stt_sell_rate),
        "exchange_txn_rate": str(cfg.exchange_txn_rate),
        "sebi_fee_rate": str(cfg.sebi_fee_rate),
        "gst_rate": str(cfg.gst_rate),
        "stamp_duty_buy_rate": str(cfg.stamp_duty_buy_rate),
    }


async def register_parquet_dataset(
    db: AsyncSession,
    *,
    name: str,
    instrument: str,
    granularity: str,
    parquet_path: Path,
) -> ResearchDataset:
    sym = instrument.strip().upper()
    if sym not in ("NIFTY", "BANKNIFTY"):
        raise AppError(
            status_code=400,
            code="UNSUPPORTED_INSTRUMENT",
            message=f"Unsupported dataset instrument '{instrument}'.",
        )
    if not parquet_path.exists():
        raise AppError(
            status_code=404,
            code="DATASET_GAP_ERROR",
            message=f"Parquet file not found at '{parquet_path}'.",
        )

    sha256 = compute_file_sha256(parquet_path)
    df = pl.scan_parquet(parquet_path).select(pl.col("exchange_ts")).collect()
    if df.is_empty():
        raise AppError(
            status_code=400,
            code="DATASET_GAP_ERROR",
            message="Parquet dataset contains zero rows.",
        )

    from_ts = df["exchange_ts"].min()
    to_ts = df["exchange_ts"].max()
    row = ResearchDataset(
        name=name,
        instrument=sym,
        granularity=granularity,
        storage_uri=str(parquet_path),
        from_utc=from_ts,
        to_utc=to_ts,
        manifest_sha256=sha256,
        row_count=df.height,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def create_and_optionally_run_experiment(
    db: AsyncSession,
    *,
    user_id: UUID,
    strategy_name: str,
    dataset_id: UUID,
    params_json: dict[str, Any],
    run_walk_forward: bool = True,
    walk_forward_folds: int = 3,
    execute_now: bool = True,
) -> tuple[ResearchExperiment, list[BacktestTrade]]:
    registry = build_default_strategy_registry()
    try:
        strategy = registry.get(strategy_name)
    except KeyError as exc:
        raise AppError(
            status_code=400,
            code="UNKNOWN_STRATEGY",
            message=f"Strategy '{strategy_name}' is not in the reviewed StrategyRegistry.",
        ) from exc

    if str(params_json.get("side", "BUY")).upper() != "BUY":
        raise AppError(
            status_code=400,
            code="FORBIDDEN_SIDE",
            message="Option selling/writing (SELL) is forbidden. Only BUY + INTRADAY is allowed.",
        )

    dataset = (
        await db.execute(select(ResearchDataset).where(ResearchDataset.id == dataset_id))
    ).scalar_one_or_none()
    if dataset is None:
        raise AppError(
            status_code=404,
            code="DATASET_NOT_FOUND",
            message="Research dataset not found.",
        )

    cost_cfg = IndiaOptionsCostConfig()
    merged_params = {
        **strategy.metadata.default_params,
        **params_json,
        "_run_walk_forward": run_walk_forward,
        "_walk_forward_folds": walk_forward_folds,
    }
    git_sha = os.getenv("GIT_COMMIT_SHA", "local-dev")[:40]

    experiment = ResearchExperiment(
        user_id=user_id,
        strategy_name=strategy.metadata.name,
        strategy_version=strategy.metadata.version,
        git_commit_sha=git_sha,
        dataset_id=dataset.id,
        params_json=merged_params,
        cost_model_json=_default_cost_model_dict(cost_cfg),
        status="queued",
        started_at=utc_now(),
    )
    db.add(experiment)
    await db.flush()

    if not execute_now:
        await db.commit()
        await db.refresh(experiment)
        return experiment, []

    trades = await execute_experiment(db, experiment=experiment, dataset=dataset)
    return experiment, trades


async def execute_experiment(
    db: AsyncSession,
    *,
    experiment: ResearchExperiment,
    dataset: ResearchDataset | None = None,
) -> list[BacktestTrade]:
    ds = (
        dataset
        or (
            await db.execute(
                select(ResearchDataset).where(ResearchDataset.id == experiment.dataset_id)
            )
        ).scalar_one_or_none()
    )
    if ds is None:
        experiment.status = "failed"
        experiment.error_message = "DATASET_NOT_FOUND"
        experiment.completed_at = utc_now()
        await db.commit()
        return []

    experiment.status = "running"
    await db.flush()

    registry = build_default_strategy_registry()
    cost_cfg = IndiaOptionsCostConfig()
    slippage_cfg = SlippageConfig()

    try:
        strategy = registry.get(experiment.strategy_name)
        bars = load_causal_option_bars(
            parquet_path=Path(ds.storage_uri),
            expected_sha256=ds.manifest_sha256,
        )
        bt_result = run_causal_backtest(
            bars=bars,
            strategy=strategy,
            params=experiment.params_json,
            cost_config=cost_cfg,
            slippage_config=slippage_cfg,
        )
        metrics = compute_performance_metrics(
            trades=bt_result.trades,
            initial_capital_inr=Decimal("100000.00"),
        )

        wf_dict: dict[str, Any] | None = None
        if bool(experiment.params_json.get("_run_walk_forward", True)):
            n_folds = int(experiment.params_json.get("_walk_forward_folds", 3))
            wf = run_walk_forward_validation(
                bars=bars,
                strategy=strategy,
                params=experiment.params_json,
                n_folds=n_folds,
                cost_config=cost_cfg,
                slippage_config=slippage_cfg,
            )
            wf_dict = wf.to_dict()

        saved_trades: list[BacktestTrade] = []
        for t in bt_result.trades:
            row = BacktestTrade(
                experiment_id=experiment.id,
                instrument=t.instrument,
                option_type=t.option_type,
                strike_price=t.strike_price,
                expiry_date=date.fromisoformat(t.expiry_date),
                side=t.side,
                qty=t.qty,
                entry_price=t.entry_price,
                exit_price=t.exit_price,
                gross_pnl=t.gross_pnl_inr,
                costs_inr=t.costs_inr,
                net_pnl=t.net_pnl_inr,
                entry_ts=t.entry_ts,
                exit_ts=t.exit_ts,
            )
            db.add(row)
            saved_trades.append(row)

        experiment.status = "succeeded"
        experiment.metrics_json = metrics.to_dict()
        experiment.walk_forward_json = wf_dict
        experiment.error_message = None
        experiment.completed_at = utc_now()
        await db.commit()
        await db.refresh(experiment)
        for tr in saved_trades:
            await db.refresh(tr)
        return saved_trades
    except (DatasetGapError, DatasetIntegrityError, ValueError, KeyError) as exc:
        experiment.status = "failed"
        experiment.error_message = str(exc)
        experiment.completed_at = utc_now()
        await db.commit()
        await db.refresh(experiment)
        return []


async def process_queued_experiments(db: AsyncSession, *, limit: int = 5) -> int:
    queued = (
        (
            await db.execute(
                select(ResearchExperiment)
                .where(ResearchExperiment.status == "queued")
                .order_by(ResearchExperiment.started_at)
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    count = 0
    for exp in queued:
        await execute_experiment(db, experiment=exp)
        count += 1
    return count


async def list_user_experiments(
    db: AsyncSession, *, user_id: UUID, limit: int = 50
) -> list[ResearchExperiment]:
    return list(
        (
            await db.execute(
                select(ResearchExperiment)
                .where(ResearchExperiment.user_id == user_id)
                .order_by(desc(ResearchExperiment.started_at))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
