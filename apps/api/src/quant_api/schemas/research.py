"""Pydantic schemas for Phase 8 Quantitative Research & Backtesting endpoints."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class StrategyMetadataView(BaseModel):
    name: str
    version: str
    description: str
    allowed_instruments: list[str]
    default_params: dict[str, Any]


class StrategyListResponse(BaseModel):
    strategies: list[StrategyMetadataView]


class ResearchDatasetView(BaseModel):
    id: UUID
    name: str
    instrument: str
    granularity: str
    storage_uri: str
    from_utc: datetime
    to_utc: datetime
    manifest_sha256: str
    row_count: int
    created_at: datetime


class DatasetListResponse(BaseModel):
    datasets: list[ResearchDatasetView]


class CreateExperimentRequest(BaseModel):
    strategy_name: str = Field(min_length=2, max_length=80)
    dataset_id: UUID
    params_json: dict[str, Any] = Field(default_factory=dict)
    run_walk_forward: bool = True
    walk_forward_folds: int = Field(default=3, ge=1, le=10)
    execute_now: bool = True


class BacktestTradeView(BaseModel):
    id: int
    instrument: str
    option_type: Literal["CE", "PE"]
    strike_price: str
    expiry_date: date
    side: Literal["BUY"]
    qty: int
    entry_price: str
    exit_price: str
    gross_pnl: str
    costs_inr: str
    net_pnl: str
    entry_ts: datetime
    exit_ts: datetime


class ResearchExperimentView(BaseModel):
    id: UUID
    user_id: UUID
    strategy_name: str
    strategy_version: str
    git_commit_sha: str
    dataset_id: UUID
    params_json: dict[str, Any]
    cost_model_json: dict[str, Any]
    status: str
    metrics_json: dict[str, Any] | None
    walk_forward_json: dict[str, Any] | None
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None


class ExperimentListResponse(BaseModel):
    experiments: list[ResearchExperimentView]


class ExperimentDetailResponse(BaseModel):
    experiment: ResearchExperimentView
    trades: list[BacktestTradeView]
