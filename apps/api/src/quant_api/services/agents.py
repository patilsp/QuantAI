"""Service layer for Phase 6 AI Agent Workforce & Human Approval Workflow.

Enforces:
- Strictly read-only DB tool queries (zero broker credentials or vault access).
- Daily token budget cap (429 AGENT_BUDGET_EXCEEDED).
- Hard wall-clock timeout and full run/assessment/approval persistence.
- Explicit human approval workflow with audit trail.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_ai_runtime.agents import build_default_agents
from quant_ai_runtime.langgraph_adapter import LangGraphAgentRuntime
from quant_ai_runtime.observability import compute_input_snapshot_hash
from quant_ai_runtime.runtime import (
    AgentName,
    AgentRunRequest,
    AgentRunResult,
    AgentRunStatus,
    ApprovalStatus,
    LLMClient,
)
from quant_ai_runtime.secret_firewall import sanitize_for_llm
from quant_ai_runtime.tool_registry import ToolRegistry
from quant_api.config import Settings, get_settings
from quant_api.db.base import utc_now
from quant_api.db.models import (
    AgentApprovalRequest,
    AgentRun,
    AuditEvent,
    FeedHealthEvent,
    IndicatorSnapshot,
    InstrumentMaster,
    MarketAssessment,
    NewsItem,
    OptionChainSnapshot,
)
from quant_api.errors import AppError
from quant_core.clock import get_nse_session_phase


def build_default_runtime() -> LangGraphAgentRuntime:
    return LangGraphAgentRuntime(build_default_agents())


def build_read_only_tool_registry(db: AsyncSession) -> ToolRegistry:
    """Build a strictly read-only tool registry backed by sanitized DB queries.

    Never queries user_credentials_vault, sessions, or passwords.
    """
    registry = ToolRegistry()

    def _normalize_quality(raw: str | None) -> str:
        val = (raw or "unavailable").lower()
        if val in ("valid", "fresh"):
            return "fresh"
        if val in ("delayed", "stale", "unavailable"):
            return val
        return "unavailable"

    async def _latest_indicator(instrument: str) -> IndicatorSnapshot | None:
        return (
            await db.execute(
                select(IndicatorSnapshot)
                .join(InstrumentMaster, IndicatorSnapshot.instrument_id == InstrumentMaster.id)
                .where(InstrumentMaster.underlying == instrument)
                .order_by(desc(IndicatorSnapshot.bar_exchange_ts))
                .limit(1)
            )
        ).scalar_one_or_none()

    async def read_market_snapshot(args: dict[str, Any]) -> dict[str, Any]:
        instrument = str(args.get("instrument", "NIFTY")).upper()
        latest_snap = await _latest_indicator(instrument)
        if latest_snap is None:
            return {
                "instrument": instrument,
                "available": False,
                "data_quality": "unavailable",
            }
        ind = latest_snap.indicators_json or {}
        return {
            "instrument": instrument,
            "available": True,
            "as_of_ts": latest_snap.bar_exchange_ts.isoformat(),
            "timeframe": latest_snap.timeframe,
            "data_quality": _normalize_quality(latest_snap.data_quality),
            "vwap": ind.get("vwap"),
        }

    async def read_technical_indicators(args: dict[str, Any]) -> dict[str, Any]:
        instrument = str(args.get("instrument", "NIFTY")).upper()
        latest_snap = await _latest_indicator(instrument)
        if latest_snap is None:
            return {
                "instrument": instrument,
                "has_snapshot": False,
                "data_quality": "unavailable",
            }
        ind = latest_snap.indicators_json or {}
        return {
            "instrument": instrument,
            "has_snapshot": True,
            "as_of_ts": latest_snap.bar_exchange_ts.isoformat(),
            "timeframe": latest_snap.timeframe,
            "data_quality": _normalize_quality(latest_snap.data_quality),
            "vwap": ind.get("vwap"),
            "ema_20": ind.get("ema_20"),
            "ema_50": ind.get("ema_50"),
            "rsi_14": ind.get("rsi_14"),
            "atr_14": ind.get("atr_14"),
            "structure_regime": ind.get("structure_regime", "ranging"),
            "mtf_bias": ind.get("mtf_bias", "neutral"),
        }

    async def read_news_digest(args: dict[str, Any]) -> dict[str, Any]:
        instrument = str(args.get("instrument", "NIFTY")).upper()
        rows = (
            (await db.execute(select(NewsItem).order_by(desc(NewsItem.received_ts)).limit(15)))
            .scalars()
            .all()
        )
        matched: list[dict[str, Any]] = []
        for row in rows:
            tags = [str(t).upper() for t in (row.instruments_json or [])]
            if not tags or instrument in tags or "MACRO" in tags or "RBI" in tags:
                matched.append(
                    {
                        "id": str(row.id),
                        "title": row.title,
                        "category": row.category,
                        "impact_level": row.impact_level,
                        "published_at": (
                            row.published_ts.isoformat()
                            if row.published_ts is not None
                            else row.received_ts.isoformat()
                        ),
                        "summary": row.ai_summary or row.title,
                    }
                )
        return {"instrument": instrument, "items": matched[:10]}

    async def read_options_summary(args: dict[str, Any]) -> dict[str, Any]:
        instrument = str(args.get("instrument", "NIFTY")).upper()
        latest_oc = (
            await db.execute(
                select(OptionChainSnapshot)
                .where(OptionChainSnapshot.underlying == instrument)
                .order_by(desc(OptionChainSnapshot.snapshot_exchange_ts))
                .limit(1)
            )
        ).scalar_one_or_none()
        if latest_oc is None:
            return {
                "instrument": instrument,
                "available": False,
                "data_quality": "unavailable",
                "pcr_oi": None,
                "atm_iv": None,
                "max_pain": None,
            }
        return {
            "instrument": instrument,
            "available": True,
            "data_quality": _normalize_quality(latest_oc.data_quality),
            "expiry_date": latest_oc.expiry_date.isoformat(),
            "pcr_oi": float(latest_oc.pcr_oi) if latest_oc.pcr_oi is not None else None,
            "atm_strike": str(latest_oc.atm_strike) if latest_oc.atm_strike is not None else None,
            "atm_straddle_price": (
                str(latest_oc.atm_straddle_price)
                if latest_oc.atm_straddle_price is not None
                else None
            ),
            "max_pain": (
                str(latest_oc.max_pain_strike) if latest_oc.max_pain_strike is not None else None
            ),
        }

    async def read_system_health(_args: dict[str, Any]) -> dict[str, Any]:
        latest_feed = (
            await db.execute(
                select(FeedHealthEvent).order_by(desc(FeedHealthEvent.occurred_at)).limit(1)
            )
        ).scalar_one_or_none()
        return {
            "db_status": "healthy",
            "redis_status": "optional_fallback",
            "feed_status": latest_feed.feed_status if latest_feed is not None else "unavailable",
            "feed_last_event_at": (
                latest_feed.occurred_at.isoformat() if latest_feed is not None else None
            ),
        }

    registry.register(
        name="read_market_snapshot",
        description="Read latest sanitized market snapshot for an instrument.",
        handler=read_market_snapshot,
    )
    registry.register(
        name="read_technical_indicators",
        description="Read deterministic Phase 3 indicator snapshot for an instrument.",
        handler=read_technical_indicators,
    )
    registry.register(
        name="read_news_digest",
        description="Read verified Phase 4 news items relevant to an instrument.",
        handler=read_news_digest,
    )
    registry.register(
        name="read_options_summary",
        description="Read deterministic Phase 7 option chain summary when available.",
        handler=read_options_summary,
    )
    registry.register(
        name="read_system_health",
        description="Read sanitized system & feed health telemetry.",
        handler=read_system_health,
    )
    return registry


async def get_tokens_used_today(db: AsyncSession, user_id: UUID) -> int:
    start_of_day = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    row = (
        await db.execute(
            select(
                func.coalesce(func.sum(AgentRun.token_input), 0),
                func.coalesce(func.sum(AgentRun.token_output), 0),
            ).where(AgentRun.user_id == user_id, AgentRun.started_at >= start_of_day)
        )
    ).one()
    return int(row[0] or 0) + int(row[1] or 0)


async def enforce_daily_token_budget(
    db: AsyncSession,
    *,
    user_id: UUID,
    settings: Settings | None = None,
) -> int:
    cfg = settings or get_settings()
    used = await get_tokens_used_today(db, user_id)
    if used >= cfg.quant_agent_daily_token_budget:
        raise AppError(
            status_code=429,
            code="AGENT_BUDGET_EXCEEDED",
            message=(
                f"Daily AI agent token budget ({cfg.quant_agent_daily_token_budget}) exceeded "
                f"(used: {used})."
            ),
        )
    return used


async def create_and_optionally_execute_run(
    db: AsyncSession,
    *,
    user_id: UUID,
    agent_name: AgentName,
    instrument: str,
    trigger_type: str = "manual",
    execute_now: bool = True,
    llm_client: LLMClient | None = None,
    settings: Settings | None = None,
) -> tuple[AgentRun, list[MarketAssessment], list[AgentApprovalRequest]]:
    cfg = settings or get_settings()
    await enforce_daily_token_budget(db, user_id=user_id, settings=cfg)

    session_state = get_nse_session_phase(datetime.now(UTC)).value
    context = sanitize_for_llm(
        {"instrument": instrument, "session_state": session_state}, strict=False
    )
    if not isinstance(context, dict):
        context = {"instrument": instrument, "session_state": session_state}

    run_row = AgentRun(
        user_id=user_id,
        agent_name=agent_name.value,
        trigger_type=trigger_type,
        status=AgentRunStatus.QUEUED.value,
        model_id=cfg.quant_agent_default_model,
        prompt_version="v1.0.0",
        input_snapshot_hash=compute_input_snapshot_hash(context),
        started_at=utc_now(),
    )
    db.add(run_row)
    await db.flush()

    if not execute_now:
        await db.commit()
        return run_row, [], []

    assessments, approvals = await execute_existing_run(
        db,
        run_row=run_row,
        instrument=instrument,
        context=context,
        llm_client=llm_client,
        settings=cfg,
    )
    return run_row, assessments, approvals


async def execute_existing_run(
    db: AsyncSession,
    *,
    run_row: AgentRun,
    instrument: str = "NIFTY",
    context: dict[str, Any] | None = None,
    llm_client: LLMClient | None = None,
    settings: Settings | None = None,
) -> tuple[list[MarketAssessment], list[AgentApprovalRequest]]:
    cfg = settings or get_settings()
    run_row.status = AgentRunStatus.RUNNING.value
    await db.flush()

    runtime = build_default_runtime()
    registry = build_read_only_tool_registry(db)
    safe_ctx = context or {
        "instrument": instrument,
        "session_state": get_nse_session_phase(datetime.now(UTC)).value,
    }
    request = AgentRunRequest(
        agent_name=AgentName(run_row.agent_name),
        instrument=instrument,
        context=safe_ctx,
        model_id=run_row.model_id,
        prompt_version=run_row.prompt_version,
        timeout_seconds=cfg.quant_agent_run_timeout_seconds,
    )

    result: AgentRunResult = await runtime.execute(
        request,
        tool_registry=registry,
        llm_client=llm_client,
    )

    run_row.status = result.status.value
    run_row.prompt_version = result.prompt_version
    run_row.input_snapshot_hash = result.input_snapshot_hash
    run_row.token_input = result.token_input
    run_row.token_output = result.token_output
    run_row.latency_ms = result.latency_ms
    run_row.error_code = result.error_code
    run_row.completed_at = utc_now()

    saved_assessments: list[MarketAssessment] = []
    for draft in result.assessments:
        assessment = MarketAssessment(
            agent_run_id=run_row.id,
            instrument=draft.instrument,
            verdict=draft.verdict.value,
            confidence_band=draft.confidence_band.value,
            summary=draft.summary,
            evidence_json=draft.evidence_json,
            data_quality=draft.data_quality.value,
        )
        db.add(assessment)
        saved_assessments.append(assessment)

    saved_approvals: list[AgentApprovalRequest] = []
    for proposal in result.proposals:
        approval = AgentApprovalRequest(
            agent_run_id=run_row.id,
            proposal_type=proposal.proposal_type,
            payload_json=proposal.payload_json,
            status=ApprovalStatus.PENDING_REVIEW.value,
        )
        db.add(approval)
        saved_approvals.append(approval)

    await db.commit()
    await db.refresh(run_row)
    for assessment in saved_assessments:
        await db.refresh(assessment)
    for approval in saved_approvals:
        await db.refresh(approval)
    return saved_assessments, saved_approvals


async def process_queued_agent_runs(
    db: AsyncSession,
    *,
    limit: int = 10,
    llm_client: LLMClient | None = None,
) -> int:
    """Execute queued agent runs (invoked by workers/ai-agents)."""
    queued_runs = (
        (
            await db.execute(
                select(AgentRun)
                .where(AgentRun.status == AgentRunStatus.QUEUED.value)
                .order_by(AgentRun.started_at)
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    processed = 0
    for run_row in queued_runs:
        await execute_existing_run(db, run_row=run_row, llm_client=llm_client)
        processed += 1
    return processed


async def decide_approval_request(
    db: AsyncSession,
    *,
    approval_id: UUID,
    reviewer_id: UUID,
    decision: str,
    review_note: str | None = None,
) -> AgentApprovalRequest:
    approval = (
        await db.execute(select(AgentApprovalRequest).where(AgentApprovalRequest.id == approval_id))
    ).scalar_one_or_none()
    if approval is None:
        raise AppError(
            status_code=404,
            code="APPROVAL_NOT_FOUND",
            message="Agent approval request not found.",
        )
    if approval.status != ApprovalStatus.PENDING_REVIEW.value:
        raise AppError(
            status_code=409,
            code="APPROVAL_ALREADY_DECIDED",
            message=f"Approval request is already '{approval.status}'.",
        )

    approval.status = decision
    approval.reviewed_by = reviewer_id
    approval.reviewed_at = utc_now()
    approval.review_note = review_note

    db.add(
        AuditEvent(
            actor_user_id=reviewer_id,
            event_type=f"agent.approval.{decision}",
            payload_json={
                "approval_id": str(approval.id),
                "proposal_type": approval.proposal_type,
                "review_note": review_note,
            },
            source="quant_api.agents",
        )
    )
    await db.commit()
    await db.refresh(approval)
    return approval


async def get_observability_summary(
    db: AsyncSession,
    *,
    user_id: UUID,
    settings: Settings | None = None,
) -> dict[str, int | None]:
    cfg = settings or get_settings()
    since = datetime.now(UTC) - timedelta(days=7)
    runs = (await db.execute(select(AgentRun).where(AgentRun.started_at >= since))).scalars().all()
    total_runs = len(runs)
    succeeded_runs = sum(1 for r in runs if r.status == AgentRunStatus.SUCCEEDED.value)
    failed_runs = sum(
        1 for r in runs if r.status in (AgentRunStatus.FAILED.value, AgentRunStatus.TIMED_OUT.value)
    )
    latencies = [r.latency_ms for r in runs if r.latency_ms is not None]
    avg_latency_ms = int(sum(latencies) / len(latencies)) if latencies else None

    tokens_used_today = await get_tokens_used_today(db, user_id)
    pending_approvals = int(
        (
            await db.execute(
                select(func.count(AgentApprovalRequest.id)).where(
                    AgentApprovalRequest.status == ApprovalStatus.PENDING_REVIEW.value
                )
            )
        ).scalar_one()
        or 0
    )
    return {
        "total_runs": total_runs,
        "succeeded_runs": succeeded_runs,
        "failed_runs": failed_runs,
        "avg_latency_ms": avg_latency_ms,
        "tokens_used_today": tokens_used_today,
        "daily_token_budget": cfg.quant_agent_daily_token_budget,
        "pending_approvals": pending_approvals,
    }
