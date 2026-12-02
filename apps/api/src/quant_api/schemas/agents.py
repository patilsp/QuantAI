"""Pydantic schemas for Phase 6 AI Agent Workforce endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

AgentNameLiteral = Literal[
    "chief_market_analyst",
    "news_intelligence_agent",
    "technical_analyst_agent",
    "options_analyst_agent",
    "strategy_research_agent",
    "engineering_maintenance_agent",
]
AssessmentVerdictLiteral = Literal[
    "bullish", "bearish", "neutral", "no_signal", "insufficient_data"
]
ConfidenceBandLiteral = Literal["low", "medium", "high", "none"]
AgentRunStatusLiteral = Literal[
    "queued", "running", "succeeded", "failed", "timed_out", "cancelled"
]
ApprovalStatusLiteral = Literal[
    "pending_review", "approved_by_human", "rejected_by_human", "expired"
]


class RunBriefingRequest(BaseModel):
    agent_name: AgentNameLiteral = "chief_market_analyst"
    instrument: Literal["NIFTY", "BANKNIFTY"] = "NIFTY"
    trigger_type: Literal["manual", "scheduled", "event"] = "manual"
    execute_now: bool = True


class MarketAssessmentView(BaseModel):
    id: UUID
    agent_run_id: UUID
    instrument: str
    verdict: str
    confidence_band: str
    summary: str
    evidence_json: dict[str, Any]
    data_quality: str
    created_at: datetime


class AgentApprovalView(BaseModel):
    id: UUID
    agent_run_id: UUID
    proposal_type: str
    payload_json: dict[str, Any]
    status: str
    reviewed_by: UUID | None
    reviewed_at: datetime | None
    review_note: str | None
    created_at: datetime


class AgentRunView(BaseModel):
    id: UUID
    user_id: UUID
    agent_name: str
    trigger_type: str
    status: str
    model_id: str
    prompt_version: str
    input_snapshot_hash: str
    token_input: int | None
    token_output: int | None
    latency_ms: int | None
    error_code: str | None
    started_at: datetime
    completed_at: datetime | None


class AgentRunDetailView(BaseModel):
    run: AgentRunView
    assessments: list[MarketAssessmentView]
    approvals: list[AgentApprovalView]


class AgentObservabilitySummary(BaseModel):
    total_runs: int
    succeeded_runs: int
    failed_runs: int
    avg_latency_ms: int | None
    tokens_used_today: int
    daily_token_budget: int
    pending_approvals: int


class AgentRunListResponse(BaseModel):
    runs: list[AgentRunView]
    observability: AgentObservabilitySummary


class AssessmentListResponse(BaseModel):
    assessments: list[MarketAssessmentView]
    next_cursor: str | None = None


class ApprovalListResponse(BaseModel):
    approvals: list[AgentApprovalView]


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approved_by_human", "rejected_by_human"]
    review_note: str | None = Field(default=None, max_length=1000)
