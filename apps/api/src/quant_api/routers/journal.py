"""Phase 9 per-user Trade Journal REST endpoints."""

from __future__ import annotations

from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, status
from quant_core.enums import Role
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.dependencies import (
    get_db_session,
    require_authenticated,
    require_role,
    verify_same_origin,
)
from quant_api.db.models import TradeJournalEntry, User
from quant_api.schemas.paper_trading import (
    JournalCreateRequest,
    JournalEntryView,
    JournalListResponse,
    JournalUpdateRequest,
)
from quant_api.services.journal import (
    create_journal_entry,
    list_journal_entries,
    update_journal_entry,
)

router = APIRouter(prefix="/journal", tags=["journal"])

_require_mutator = require_role(Role.OWNER_ADMIN, Role.TRADER)


def _to_view(row: TradeJournalEntry) -> JournalEntryView:
    return JournalEntryView(
        id=row.id,
        paper_position_id=row.paper_position_id,
        execution_mode=cast(Literal["paper", "manual_live_log"], row.execution_mode),
        setup_tag=row.setup_tag,
        rationale=row.rationale,
        post_trade_notes=row.post_trade_notes,
        emotion_tag=row.emotion_tag,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("", response_model=JournalListResponse)
async def get_journal(
    current_user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> JournalListResponse:
    rows = await list_journal_entries(db, user_id=current_user.id)
    return JournalListResponse(entries=[_to_view(r) for r in rows])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=JournalEntryView,
    dependencies=[Depends(verify_same_origin)],
)
async def post_journal(
    payload: JournalCreateRequest,
    current_user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> JournalEntryView:
    row = await create_journal_entry(
        db,
        user_id=current_user.id,
        execution_mode=payload.execution_mode,
        setup_tag=payload.setup_tag,
        rationale=payload.rationale,
        paper_position_id=payload.paper_position_id,
        post_trade_notes=payload.post_trade_notes,
        emotion_tag=payload.emotion_tag,
    )
    return _to_view(row)


@router.patch(
    "/{entry_id}",
    response_model=JournalEntryView,
    dependencies=[Depends(verify_same_origin)],
)
async def patch_journal(
    entry_id: UUID,
    payload: JournalUpdateRequest,
    current_user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> JournalEntryView:
    row = await update_journal_entry(
        db,
        user_id=current_user.id,
        entry_id=entry_id,
        setup_tag=payload.setup_tag,
        rationale=payload.rationale,
        post_trade_notes=payload.post_trade_notes,
        emotion_tag=payload.emotion_tag,
    )
    return _to_view(row)
