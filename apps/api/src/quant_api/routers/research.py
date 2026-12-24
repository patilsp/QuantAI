"""Phase 8 Quantitative Research & Backtesting REST endpoints."""

from __future__ import annotations

from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.dependencies import (
    get_db_session,
    require_authenticated,
    require_role,
    verify_same_origin,
)
from quant_api.db.models import BacktestTrade, ResearchDataset, ResearchExperiment, User
from quant_api.errors import AppError
from quant_api.schemas.research import (
    BacktestTradeView,
    CreateExperimentRequest,
    DatasetListResponse,
    ExperimentDetailResponse,
    ExperimentListResponse,
    ResearchDatasetView,
    ResearchExperimentView,
    StrategyListResponse,
    StrategyMetadataView,
)
from quant_api.services.research import (
    create_and_optionally_run_experiment,
    list_user_experiments,
)
from quant_core.enums import Role
from quant_core.research import build_default_strategy_registry

router = APIRouter(prefix="/research", tags=["research"])

_require_mutator = require_role(Role.OWNER_ADMIN, Role.TRADER)


def _to_exp_view(row: ResearchExperiment) -> ResearchExperimentView:
    return ResearchExperimentView(
        id=row.id,
        user_id=row.user_id,
        strategy_name=row.strategy_name,
        strategy_version=row.strategy_version,
        git_commit_sha=row.git_commit_sha,
        dataset_id=row.dataset_id,
        params_json=row.params_json,
        cost_model_json=row.cost_model_json,
        status=row.status,
        metrics_json=row.metrics_json,
        walk_forward_json=row.walk_forward_json,
        error_message=row.error_message,
        started_at=row.started_at,
        completed_at=row.completed_at,
    )


def _to_trade_view(row: BacktestTrade) -> BacktestTradeView:
    return BacktestTradeView(
        id=row.id,
        instrument=row.instrument,
        option_type=cast(Literal["CE", "PE"], row.option_type),
        strike_price=str(row.strike_price),
        expiry_date=row.expiry_date,
        side=cast(Literal["BUY"], row.side),
        qty=row.qty,
        entry_price=str(row.entry_price),
        exit_price=str(row.exit_price),
        gross_pnl=str(row.gross_pnl),
        costs_inr=str(row.costs_inr),
        net_pnl=str(row.net_pnl),
        entry_ts=row.entry_ts,
        exit_ts=row.exit_ts,
    )


@router.get("/strategies", response_model=StrategyListResponse)
async def list_strategies(
    _current_user: User = Depends(require_authenticated),
) -> StrategyListResponse:
    registry = build_default_strategy_registry()
    return StrategyListResponse(
        strategies=[
            StrategyMetadataView(
                name=m.name,
                version=m.version,
                description=m.description,
                allowed_instruments=list(m.allowed_instruments),
                default_params=m.default_params,
            )
            for m in registry.list_metadata()
        ]
    )


@router.get("/datasets", response_model=DatasetListResponse)
async def list_datasets(
    _current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> DatasetListResponse:
    rows = (
        (await db.execute(select(ResearchDataset).order_by(desc(ResearchDataset.created_at))))
        .scalars()
        .all()
    )
    return DatasetListResponse(
        datasets=[
            ResearchDatasetView(
                id=r.id,
                name=r.name,
                instrument=r.instrument,
                granularity=r.granularity,
                storage_uri=r.storage_uri,
                from_utc=r.from_utc,
                to_utc=r.to_utc,
                manifest_sha256=r.manifest_sha256,
                row_count=r.row_count,
                created_at=r.created_at,
            )
            for r in rows
        ]
    )


@router.post(
    "/experiments",
    status_code=status.HTTP_201_CREATED,
    response_model=ExperimentDetailResponse,
    dependencies=[Depends(verify_same_origin)],
)
async def create_experiment(
    payload: CreateExperimentRequest,
    current_user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> ExperimentDetailResponse:
    experiment, trades = await create_and_optionally_run_experiment(
        db,
        user_id=current_user.id,
        strategy_name=payload.strategy_name,
        dataset_id=payload.dataset_id,
        params_json=payload.params_json,
        run_walk_forward=payload.run_walk_forward,
        walk_forward_folds=payload.walk_forward_folds,
        execute_now=payload.execute_now,
    )
    return ExperimentDetailResponse(
        experiment=_to_exp_view(experiment),
        trades=[_to_trade_view(t) for t in trades],
    )


@router.get("/experiments", response_model=ExperimentListResponse)
async def list_experiments(
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> ExperimentListResponse:
    rows = await list_user_experiments(db, user_id=current_user.id, limit=limit)
    return ExperimentListResponse(experiments=[_to_exp_view(r) for r in rows])


@router.get("/experiments/{experiment_id}", response_model=ExperimentDetailResponse)
async def get_experiment(
    experiment_id: UUID,
    current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> ExperimentDetailResponse:
    exp = (
        await db.execute(
            select(ResearchExperiment).where(
                ResearchExperiment.id == experiment_id,
                ResearchExperiment.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if exp is None:
        raise AppError(
            status_code=404,
            code="EXPERIMENT_NOT_FOUND",
            message="Research experiment not found.",
        )

    trades = (
        (
            await db.execute(
                select(BacktestTrade)
                .where(BacktestTrade.experiment_id == exp.id)
                .order_by(BacktestTrade.entry_ts)
            )
        )
        .scalars()
        .all()
    )
    return ExperimentDetailResponse(
        experiment=_to_exp_view(exp),
        trades=[_to_trade_view(t) for t in trades],
    )
