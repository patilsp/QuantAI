"""Pydantic schemas for Phase 5 Smart Alerts endpoints."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from quant_core.enums import AlertSeverity, AlertStatus, DeliveryChannel, Instrument

RuleType = Literal["price", "technical", "news", "volatility", "system_health"]


class AlertRuleCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    rule_type: RuleType
    instrument: Instrument | None = None
    condition_json: dict[str, Any]
    severity: AlertSeverity = AlertSeverity.MEDIUM
    channels: list[DeliveryChannel] = Field(default_factory=lambda: [DeliveryChannel.IN_APP])
    cooldown_seconds: int = Field(default=300, ge=60, le=86400)


class AlertRuleUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    enabled: bool | None = None
    severity: AlertSeverity | None = None
    cooldown_seconds: int | None = Field(default=None, ge=60, le=86400)


class AlertRuleSummary(BaseModel):
    id: UUID
    name: str
    rule_type: RuleType
    instrument: Instrument | None = None
    condition_json: dict[str, Any]
    severity: AlertSeverity
    channels: list[DeliveryChannel]
    cooldown_seconds: int
    enabled: bool
    created_at: datetime


class AlertRuleListResponse(BaseModel):
    items: list[AlertRuleSummary]


class AlertEventSummary(BaseModel):
    id: UUID
    rule_id: UUID
    status: AlertStatus
    severity: AlertSeverity
    title: str
    trigger_snapshot_json: dict[str, Any]
    data_quality: str
    occurred_at: datetime
    acknowledged_at: datetime | None = None


class AlertEventListResponse(BaseModel):
    items: list[AlertEventSummary]
    next_cursor: str | None = None


class TelegramConfigRequest(BaseModel):
    bot_token: str = Field(min_length=10, max_length=256)
    chat_id: str = Field(min_length=2, max_length=64)


class TelegramTestResponse(BaseModel):
    delivered: bool
    error: str | None = None
