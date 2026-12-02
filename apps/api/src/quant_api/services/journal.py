"""Per-user Trade Journal CRUD service (Phase 9)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.db.models import TradeJournalEntry
from quant_api.errors import AppError


async def list_journal_entries(
    db: AsyncSession, *, user_id: UUID, limit: int = 50
) -> list[TradeJournalEntry]:
    return list(
        (
            await db.execute(
                select(TradeJournalEntry)
                .where(TradeJournalEntry.user_id == user_id)
                .order_by(desc(TradeJournalEntry.created_at))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )


async def create_journal_entry(
    db: AsyncSession,
    *,
    user_id: UUID,
    execution_mode: str,
    setup_tag: str,
    rationale: str,
    paper_position_id: UUID | None = None,
    post_trade_notes: str | None = None,
    emotion_tag: str | None = None,
) -> TradeJournalEntry:
    entry = TradeJournalEntry(
        user_id=user_id,
        paper_position_id=paper_position_id,
        execution_mode=execution_mode,
        setup_tag=setup_tag,
        rationale=rationale,
        post_trade_notes=post_trade_notes,
        emotion_tag=emotion_tag,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


async def update_journal_entry(
    db: AsyncSession,
    *,
    user_id: UUID,
    entry_id: UUID,
    setup_tag: str | None = None,
    rationale: str | None = None,
    post_trade_notes: str | None = None,
    emotion_tag: str | None = None,
) -> TradeJournalEntry:
    entry = (
        await db.execute(
            select(TradeJournalEntry).where(
                TradeJournalEntry.id == entry_id,
                TradeJournalEntry.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if entry is None:
        raise AppError(
            status_code=404,
            code="JOURNAL_ENTRY_NOT_FOUND",
            message="Trade journal entry not found.",
        )

    if setup_tag is not None:
        entry.setup_tag = setup_tag
    if rationale is not None:
        entry.rationale = rationale
    if post_trade_notes is not None:
        entry.post_trade_notes = post_trade_notes
    if emotion_tag is not None:
        entry.emotion_tag = emotion_tag

    await db.commit()
    await db.refresh(entry)
    return entry
