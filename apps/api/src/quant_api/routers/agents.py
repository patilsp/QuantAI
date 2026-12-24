"""Phase 6 AI Agent Workforce REST endpoints with RBAC & human-approval workflow."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_ai_runtime.runtime import AgentName
from quant_api.auth.dependencies import (
    get_db_session,
    require_authenticated,
    require_role,
    verify_same_origin,
)
from quant_api.config import Settings
from quant_api.db.models import AgentApprovalRequest, AgentRun, MarketAssessment, User
from quant_api.errors import AppError
from quant_api.schemas.agents import (
    AgentApprovalView,
    AgentObservabilitySummary,
    AgentRunDetailView,
    AgentRunListResponse,
    AgentRunView,
    ApprovalDecisionRequest,
    ApprovalListResponse,
    AssessmentListResponse,
    MarketAssessmentView,
    RunBriefingRequest,
)
from quant_api.services.agents import (
    create_and_optionally_execute_run,
    decide_approval_request,
    get_observability_summary,
)
from quant_core.enums import Role

router = APIRouter(prefix="/agents", tags=["agents"])

_require_mutator = require_role(Role.OWNER_ADMIN, Role.TRADER)


def _to_run_view(row: AgentRun) -> AgentRunView:
    return AgentRunView(
        id=row.id,
        user_id=row.user_id,
        agent_name=row.agent_name,
        trigger_type=row.trigger_type,
        status=row.status,
        model_id=row.model_id,
        prompt_version=row.prompt_version,
        input_snapshot_hash=row.input_snapshot_hash,
        token_input=row.token_input,
        token_output=row.token_output,
        latency_ms=row.latency_ms,
        error_code=row.error_code,
        started_at=row.started_at,
        completed_at=row.completed_at,
    )


def _to_assessment_view(row: MarketAssessment) -> MarketAssessmentView:
    return MarketAssessmentView(
        id=row.id,
        agent_run_id=row.agent_run_id,
        instrument=row.instrument,
        verdict=row.verdict,
        confidence_band=row.confidence_band,
        summary=row.summary,
        evidence_json=row.evidence_json,
        data_quality=row.data_quality,
        created_at=row.created_at,
    )


def _to_approval_view(row: AgentApprovalRequest) -> AgentApprovalView:
    return AgentApprovalView(
        id=row.id,
        agent_run_id=row.agent_run_id,
        proposal_type=row.proposal_type,
        payload_json=row.payload_json,
        status=row.status,
        reviewed_by=row.reviewed_by,
        reviewed_at=row.reviewed_at,
        review_note=row.review_note,
        created_at=row.created_at,
    )


@router.post(
    "/briefings/run",
    status_code=status.HTTP_201_CREATED,
    response_model=AgentRunDetailView,
    dependencies=[Depends(verify_same_origin)],
)
async def run_agent_briefing(
    payload: RunBriefingRequest,
    request: Request,
    current_user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> AgentRunDetailView:
    settings: Settings = request.app.state.settings
    run_row, assessments, approvals = await create_and_optionally_execute_run(
        db,
        user_id=current_user.id,
        agent_name=AgentName(payload.agent_name),
        instrument=payload.instrument,
        trigger_type=payload.trigger_type,
        execute_now=payload.execute_now,
        settings=settings,
    )
    return AgentRunDetailView(
        run=_to_run_view(run_row),
        assessments=[_to_assessment_view(a) for a in assessments],
        approvals=[_to_approval_view(p) for p in approvals],
    )


@router.get("/runs", response_model=AgentRunListResponse)
async def list_agent_runs(
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> AgentRunListResponse:
    settings: Settings = request.app.state.settings
    rows = (
        (await db.execute(select(AgentRun).order_by(desc(AgentRun.started_at)).limit(limit)))
        .scalars()
        .all()
    )
    obs = await get_observability_summary(db, user_id=current_user.id, settings=settings)
    return AgentRunListResponse(
        runs=[_to_run_view(r) for r in rows],
        observability=AgentObservabilitySummary(
            total_runs=int(obs["total_runs"] or 0),
            succeeded_runs=int(obs["succeeded_runs"] or 0),
            failed_runs=int(obs["failed_runs"] or 0),
            avg_latency_ms=obs["avg_latency_ms"],
            tokens_used_today=int(obs["tokens_used_today"] or 0),
            daily_token_budget=int(obs["daily_token_budget"] or 0),
            pending_approvals=int(obs["pending_approvals"] or 0),
        ),
    )


@router.get("/runs/{run_id}", response_model=AgentRunDetailView)
async def get_agent_run(
    run_id: UUID,
    _current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> AgentRunDetailView:
    run_row = (await db.execute(select(AgentRun).where(AgentRun.id == run_id))).scalar_one_or_none()
    if run_row is None:
        raise AppError(status_code=404, code="AGENT_RUN_NOT_FOUND", message="Agent run not found.")

    assessments = (
        (
            await db.execute(
                select(MarketAssessment)
                .where(MarketAssessment.agent_run_id == run_id)
                .order_by(desc(MarketAssessment.created_at))
            )
        )
        .scalars()
        .all()
    )
    approvals = (
        (
            await db.execute(
                select(AgentApprovalRequest)
                .where(AgentApprovalRequest.agent_run_id == run_id)
                .order_by(desc(AgentApprovalRequest.created_at))
            )
        )
        .scalars()
        .all()
    )

    return AgentRunDetailView(
        run=_to_run_view(run_row),
        assessments=[_to_assessment_view(a) for a in assessments],
        approvals=[_to_approval_view(p) for p in approvals],
    )


@router.get("/assessments", response_model=AssessmentListResponse)
async def list_assessments(
    instrument: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    cursor: UUID | None = Query(default=None),
    _current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> AssessmentListResponse:
    stmt = select(MarketAssessment)
    if instrument:
        stmt = stmt.where(MarketAssessment.instrument == instrument.upper())
    if cursor is not None:
        cursor_row = (
            await db.execute(select(MarketAssessment).where(MarketAssessment.id == cursor))
        ).scalar_one_or_none()
        if cursor_row is not None:
            stmt = stmt.where(MarketAssessment.created_at < cursor_row.created_at)

    rows = (
        (await db.execute(stmt.order_by(desc(MarketAssessment.created_at)).limit(limit + 1)))
        .scalars()
        .all()
    )
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    next_cursor = str(page_rows[-1].id) if has_more and page_rows else None
    return AssessmentListResponse(
        assessments=[_to_assessment_view(a) for a in page_rows],
        next_cursor=next_cursor,
    )


@router.get("/approvals", response_model=ApprovalListResponse)
async def list_approvals(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    _current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> ApprovalListResponse:
    stmt = select(AgentApprovalRequest)
    if status_filter:
        stmt = stmt.where(AgentApprovalRequest.status == status_filter)
    rows = (
        (await db.execute(stmt.order_by(desc(AgentApprovalRequest.created_at)).limit(limit)))
        .scalars()
        .all()
    )
    return ApprovalListResponse(approvals=[_to_approval_view(p) for p in rows])


@router.post(
    "/approvals/{approval_id}/decision",
    response_model=AgentApprovalView,
    dependencies=[Depends(verify_same_origin)],
)
async def decide_approval(
    approval_id: UUID,
    payload: ApprovalDecisionRequest,
    current_user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> AgentApprovalView:
    updated = await decide_approval_request(
        db,
        approval_id=approval_id,
        reviewer_id=current_user.id,
        decision=payload.decision,
        review_note=payload.review_note,
    )
    return _to_approval_view(updated)
