"""Phase 10 Engineering Autonomy admin endpoints (owner_admin ONLY)."""

from __future__ import annotations

from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.dependencies import (
    get_db_session,
    require_role,
    verify_same_origin,
)
from quant_api.db.models import AuditEvent, EngineeringTask, User
from quant_api.errors import AppError
from quant_api.schemas.engineering import (
    EngineeringTaskDecisionRequest,
    EngineeringTaskListResponse,
    EngineeringTaskView,
)
from quant_core.enums import Role

router = APIRouter(prefix="/admin/engineering", tags=["engineering"])

_require_owner = require_role(Role.OWNER_ADMIN)


def _to_view(row: EngineeringTask) -> EngineeringTaskView:
    return EngineeringTaskView(
        id=row.id,
        task_type=cast(
            Literal["ci_diagnosis", "dep_update", "doc_drift", "issue_triage", "release_prep"],
            row.task_type,
        ),
        status=cast(
            Literal[
                "queued",
                "running",
                "awaiting_approval",
                "approved",
                "rejected",
                "completed",
                "failed",
            ],
            row.status,
        ),
        github_issue_url=row.github_issue_url,
        github_pr_url=row.github_pr_url,
        summary=row.summary,
        verification_output_json=row.verification_output_json,
        approved_by=row.approved_by,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("/tasks", response_model=EngineeringTaskListResponse)
async def list_engineering_tasks(
    limit: int = Query(default=50, ge=1, le=100),
    _owner: User = Depends(_require_owner),
    db: AsyncSession = Depends(get_db_session),
) -> EngineeringTaskListResponse:
    rows = (
        (
            await db.execute(
                select(EngineeringTask).order_by(desc(EngineeringTask.created_at)).limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return EngineeringTaskListResponse(tasks=[_to_view(r) for r in rows])


@router.post(
    "/tasks/{task_id}/decision",
    response_model=EngineeringTaskView,
    dependencies=[Depends(verify_same_origin)],
)
async def decide_engineering_task(
    task_id: UUID,
    payload: EngineeringTaskDecisionRequest,
    owner: User = Depends(_require_owner),
    db: AsyncSession = Depends(get_db_session),
) -> EngineeringTaskView:
    task = (
        await db.execute(select(EngineeringTask).where(EngineeringTask.id == task_id))
    ).scalar_one_or_none()
    if task is None:
        raise AppError(
            status_code=404,
            code="ENGINEERING_TASK_NOT_FOUND",
            message="Engineering autonomy task not found.",
        )
    if task.status != "awaiting_approval":
        raise AppError(
            status_code=409,
            code="TASK_NOT_AWAITING_APPROVAL",
            message=f"Task status is '{task.status}', not 'awaiting_approval'.",
        )

    task.status = payload.decision
    task.approved_by = owner.id
    db.add(
        AuditEvent(
            actor_user_id=owner.id,
            event_type=f"engineering.task.{payload.decision}",
            payload_json={
                "task_id": str(task.id),
                "task_type": task.task_type,
                "note": payload.note,
            },
            source="quant_api.engineering",
        )
    )
    await db.commit()
    await db.refresh(task)
    return _to_view(task)
