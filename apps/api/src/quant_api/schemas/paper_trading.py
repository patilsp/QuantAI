"""Pydantic schemas for Phase 9 Risk Guardian, Paper Trading, and Trade Journal."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class RiskProfileView(BaseModel):
    user_id: UUID
    allocated_capital_inr: str
    max_daily_loss_inr: str
    max_risk_per_trade_inr: str
    max_deployment_pct: str
    max_trades_per_day: int
    max_concurrent_positions: int
    max_consecutive_losses: int
    manual_halt: bool
    updated_at: datetime


class RiskProfileUpdateRequest(BaseModel):
    allocated_capital_inr: Decimal | None = Field(default=None, gt=0)
    max_daily_loss_inr: Decimal | None = Field(default=None, gt=0)
    max_risk_per_trade_inr: Decimal | None = Field(default=None, gt=0)
    max_deployment_pct: Decimal | None = Field(default=None, gt=0, le=100)
    max_trades_per_day: int | None = Field(default=None, ge=1, le=50)
    max_concurrent_positions: int | None = Field(default=None, ge=1, le=20)
    max_consecutive_losses: int | None = Field(default=None, ge=1, le=20)
    manual_halt: bool | None = None


class PaperEntryRequest(BaseModel):
    instrument: Literal["NIFTY", "BANKNIFTY"]
    option_type: Literal["CE", "PE"]
    strike_price: Decimal = Field(gt=0)
    expiry_date: date
    qty: int = Field(gt=0)
    reference_price: Decimal = Field(gt=0)
    bid: Decimal | None = Field(default=None, gt=0)
    ask: Decimal | None = Field(default=None, gt=0)
    stop_loss_price: Decimal | None = Field(default=None, gt=0)
    target_price: Decimal | None = Field(default=None, gt=0)
    data_quality: Literal["valid", "delayed", "stale", "missing", "unknown"] = "valid"
    clock_skew_ms: int = 0
    contract_is_liquid: bool = True


class PaperOrderView(BaseModel):
    id: UUID
    risk_eval_id: UUID
    instrument: str
    option_type: str
    strike_price: str
    expiry_date: date
    side: Literal["BUY"]
    product_type: Literal["INTRADAY"]
    order_action: str
    qty: int
    fill_price: str | None
    costs_inr: str | None
    status: str
    idempotency_key: str
    created_at: datetime
    filled_at: datetime | None


class PaperPositionView(BaseModel):
    id: UUID
    instrument: str
    option_type: str
    strike_price: str
    expiry_date: date
    qty: int
    avg_entry_price: str
    stop_loss_price: str | None
    target_price: str | None
    exit_price: str | None
    costs_inr: str | None
    realized_pnl_inr: str | None
    status: str
    opened_at: datetime
    closed_at: datetime | None


class PaperEntryResponse(BaseModel):
    order: PaperOrderView
    position: PaperPositionView | None
    risk_eval_id: UUID
    risk_decision: str


class PaperPositionListResponse(BaseModel):
    positions: list[PaperPositionView]


class PaperClosePositionRequest(BaseModel):
    exit_reference_price: Decimal = Field(gt=0)
    bid: Decimal | None = Field(default=None, gt=0)
    ask: Decimal | None = Field(default=None, gt=0)


class PaperPerformanceResponse(BaseModel):
    allocated_capital_inr: str
    currently_deployed_inr: str
    capital_utilization_pct: str
    open_positions: int
    closed_trades: int
    realized_pnl_inr: str
    total_costs_inr: str
    win_rate_pct: str | None
    expectancy_inr: str | None
    manual_halt: bool


class JournalEntryView(BaseModel):
    id: UUID
    paper_position_id: UUID | None
    execution_mode: Literal["paper", "manual_live_log"]
    setup_tag: str
    rationale: str
    post_trade_notes: str | None
    emotion_tag: str | None
    created_at: datetime
    updated_at: datetime


class JournalListResponse(BaseModel):
    entries: list[JournalEntryView]


class JournalCreateRequest(BaseModel):
    paper_position_id: UUID | None = None
    execution_mode: Literal["paper", "manual_live_log"] = "paper"
    setup_tag: str = Field(min_length=1, max_length=64)
    rationale: str = Field(min_length=1, max_length=2000)
    post_trade_notes: str | None = Field(default=None, max_length=2000)
    emotion_tag: str | None = Field(default=None, max_length=32)


class JournalUpdateRequest(BaseModel):
    setup_tag: str | None = Field(default=None, min_length=1, max_length=64)
    rationale: str | None = Field(default=None, min_length=1, max_length=2000)
    post_trade_notes: str | None = Field(default=None, max_length=2000)
    emotion_tag: str | None = Field(default=None, max_length=32)
