"""Pydantic schemas for Phase 4 News Intelligence endpoints."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class NewsSourceSummary(BaseModel):
    id: UUID
    name: str
    source_tier: Literal["official", "tier1_wire", "secondary"]
    base_url: str
    enabled: bool
    poll_interval_sec: int


class NewsSourceListResponse(BaseModel):
    items: list[NewsSourceSummary]


class NewsSourceUpdateRequest(BaseModel):
    enabled: bool | None = None
    poll_interval_sec: int | None = Field(default=None, ge=30, le=86400)


class NewsItemSummary(BaseModel):
    id: UUID
    source_id: UUID
    source_name: str
    source_tier: Literal["official", "tier1_wire", "secondary"]
    title: str
    source_url: str
    published_ts: datetime | None = None
    received_ts: datetime
    instruments: list[str]
    category: str
    impact_level: Literal["high", "medium", "low", "unknown"]
    verification_status: Literal["verified_official", "corroborated", "unverified"]
    corroboration_count: int
    ai_summary: str | None = None
    ai_model: str | None = None


class NewsItemListResponse(BaseModel):
    items: list[NewsItemSummary]
    next_cursor: str | None = None


class NewsSyncResponse(BaseModel):
    sources_polled: int
    items_inserted: int
    items_deduplicated: int
    failed_sources: list[str]
    synced_at_utc: datetime
