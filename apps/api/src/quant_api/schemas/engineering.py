"""Pydantic schemas for Phase 10 Engineering Autonomy admin endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class EngineeringTaskView(BaseModel):
    id: UUID
    task_type: Literal["ci_diagnosis", "dep_update", "doc_drift", "issue_triage", "release_prep"]
    status: Literal[
        "queued", "running", "awaiting_approval", "approved", "rejected", "completed", "failed"
    ]
    github_issue_url: str | None
    github_pr_url: str | None
    summary: str
    verification_output_json: dict[str, Any]
    approved_by: UUID | None
    created_at: datetime
    updated_at: datetime


class EngineeringTaskListResponse(BaseModel):
    tasks: list[EngineeringTaskView]


class EngineeringTaskDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str | None = Field(default=None, max_length=1000)
