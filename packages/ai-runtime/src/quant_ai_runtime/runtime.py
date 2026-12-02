"""Thin internal AgentRuntime protocol and strict advisory schemas (ADR-006)."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Protocol

from pydantic import BaseModel, Field

from quant_ai_runtime.tool_registry import ToolRegistry


class AgentName(StrEnum):
    CHIEF_MARKET_ANALYST = "chief_market_analyst"
    NEWS_INTELLIGENCE_AGENT = "news_intelligence_agent"
    TECHNICAL_ANALYST_AGENT = "technical_analyst_agent"
    OPTIONS_ANALYST_AGENT = "options_analyst_agent"
    STRATEGY_RESEARCH_AGENT = "strategy_research_agent"
    ENGINEERING_MAINTENANCE_AGENT = "engineering_maintenance_agent"


class AssessmentVerdict(StrEnum):
    """Strictly advisory market verdicts — never buy/sell execution commands."""

    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"
    NO_SIGNAL = "no_signal"
    INSUFFICIENT_DATA = "insufficient_data"


class ConfidenceBand(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    NONE = "none"


class AgentDataQuality(StrEnum):
    FRESH = "fresh"
    DELAYED = "delayed"
    STALE = "stale"
    UNAVAILABLE = "unavailable"


class AgentRunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"


class ApprovalStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    APPROVED_BY_HUMAN = "approved_by_human"
    REJECTED_BY_HUMAN = "rejected_by_human"
    EXPIRED = "expired"


class AssessmentDraft(BaseModel):
    instrument: str = Field(min_length=2, max_length=16)
    verdict: AssessmentVerdict
    confidence_band: ConfidenceBand
    summary: str = Field(min_length=1, max_length=2000)
    evidence_json: dict[str, Any] = Field(default_factory=dict)
    data_quality: AgentDataQuality


class ApprovalProposalDraft(BaseModel):
    proposal_type: str = Field(min_length=2, max_length=32)
    payload_json: dict[str, Any] = Field(default_factory=dict)


class AgentRunRequest(BaseModel):
    agent_name: AgentName
    instrument: str = Field(default="NIFTY", min_length=2, max_length=16)
    context: dict[str, Any] = Field(default_factory=dict)
    model_id: str = Field(default="deterministic-advisory-v1", min_length=1, max_length=64)
    prompt_version: str = Field(default="v1.0.0", min_length=1, max_length=32)
    timeout_seconds: int = Field(default=60, ge=1, le=180)
    max_steps: int = Field(default=6, ge=1, le=20)


class AgentRunResult(BaseModel):
    agent_name: AgentName
    status: AgentRunStatus
    model_id: str
    prompt_version: str
    input_snapshot_hash: str
    token_input: int | None = None
    token_output: int | None = None
    latency_ms: int
    error_code: str | None = None
    assessments: list[AssessmentDraft] = Field(default_factory=list)
    proposals: list[ApprovalProposalDraft] = Field(default_factory=list)
    steps_executed: int = 0


class LLMCompletion(BaseModel):
    text: str
    token_input: int = Field(ge=0)
    token_output: int = Field(ge=0)
    model_id: str


class LLMClient(Protocol):
    """Provider-agnostic LLM client interface (mockable in tests)."""

    async def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model_id: str,
    ) -> LLMCompletion: ...


class AdvisoryAgent(Protocol):
    """Protocol implemented by each of the 6 specialized advisory agents."""

    name: AgentName
    prompt_version: str

    async def run(
        self,
        *,
        instrument: str,
        sanitized_context: dict[str, Any],
        tool_registry: ToolRegistry,
        llm_client: LLMClient | None,
        model_id: str,
    ) -> tuple[list[AssessmentDraft], list[ApprovalProposalDraft], int, int]: ...


class AgentRuntime(Protocol):
    """Thin internal orchestration boundary (ADR-006)."""

    async def execute(
        self,
        request: AgentRunRequest,
        *,
        tool_registry: ToolRegistry,
        llm_client: LLMClient | None = None,
    ) -> AgentRunResult: ...
