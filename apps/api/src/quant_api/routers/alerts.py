"""Phase 5 Smart Alerts REST endpoints with strict per-user isolation and RBAC."""

from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from quant_core.clock import MarketClock
from quant_core.enums import AlertSeverity, AlertStatus, DeliveryChannel, Instrument, Role
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.crypto import VaultCipher
from quant_api.auth.dependencies import (
    get_db_session,
    require_authenticated,
    require_role,
    verify_same_origin,
)
from quant_api.auth.sessions import record_audit_event
from quant_api.config import Settings
from quant_api.db.models import AlertEvent, AlertRule, User
from quant_api.errors import AppError
from quant_api.schemas.alerts import (
    AlertEventListResponse,
    AlertEventSummary,
    AlertRuleCreateRequest,
    AlertRuleListResponse,
    AlertRuleSummary,
    AlertRuleUpdateRequest,
    RuleType,
    TelegramConfigRequest,
    TelegramTestResponse,
)
from quant_api.services.alerts import (
    load_telegram_credentials,
    send_telegram_message,
    store_telegram_credentials,
)

router = APIRouter(prefix="/alerts", tags=["alerts"])

_require_mutator = require_role(Role.OWNER_ADMIN, Role.TRADER)


def _to_rule_summary(rule: AlertRule) -> AlertRuleSummary:
    return AlertRuleSummary(
        id=rule.id,
        name=rule.name,
        rule_type=cast(RuleType, rule.rule_type),
        instrument=Instrument(rule.instrument) if rule.instrument else None,
        condition_json=dict(rule.condition_json),
        severity=AlertSeverity(rule.severity),
        channels=[DeliveryChannel(c) for c in (rule.channels_json or ["in_app"])],
        cooldown_seconds=rule.cooldown_seconds,
        enabled=rule.enabled,
        created_at=rule.created_at,
    )


def _to_event_summary(event: AlertEvent) -> AlertEventSummary:
    return AlertEventSummary(
        id=event.id,
        rule_id=event.rule_id,
        status=AlertStatus(event.status),
        severity=AlertSeverity(event.severity),
        title=event.title,
        trigger_snapshot_json=dict(event.trigger_snapshot_json),
        data_quality=event.data_quality,
        occurred_at=event.occurred_at,
        acknowledged_at=event.acknowledged_at,
    )


@router.get("/rules", response_model=AlertRuleListResponse)
async def list_rules(
    user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> AlertRuleListResponse:
    """List the authenticated user's own alert rules."""
    rows = list(
        (
            await db.execute(
                select(AlertRule)
                .where(AlertRule.user_id == user.id)
                .order_by(AlertRule.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return AlertRuleListResponse(items=[_to_rule_summary(r) for r in rows])


@router.post("/rules", response_model=AlertRuleSummary, status_code=status.HTTP_201_CREATED)
async def create_rule(
    payload: AlertRuleCreateRequest,
    request: Request,
    user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> AlertRuleSummary:
    """Create a deterministic alert rule (owner_admin / trader only)."""
    verify_same_origin(request)
    clock: MarketClock = request.app.state.clock
    now_utc = clock.now_utc()

    rule = AlertRule(
        user_id=user.id,
        name=payload.name.strip(),
        rule_type=payload.rule_type,
        instrument=payload.instrument.value if payload.instrument else None,
        condition_json=payload.condition_json,
        severity=payload.severity.value,
        channels_json=[c.value for c in payload.channels],
        cooldown_seconds=payload.cooldown_seconds,
        enabled=True,
        created_at=now_utc,
        updated_at=now_utc,
    )
    db.add(rule)
    await db.flush()
    return _to_rule_summary(rule)


@router.patch("/rules/{rule_id}", response_model=AlertRuleSummary)
async def update_rule(
    rule_id: UUID,
    payload: AlertRuleUpdateRequest,
    request: Request,
    user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> AlertRuleSummary:
    """Update own alert rule (strict per-user isolation)."""
    verify_same_origin(request)
    clock: MarketClock = request.app.state.clock

    rule = await db.get(AlertRule, rule_id)
    if rule is None or rule.user_id != user.id:
        raise AppError(
            code="ALERT_RULE_NOT_FOUND",
            message="Alert rule not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if payload.name is not None:
        rule.name = payload.name.strip()
    if payload.enabled is not None:
        rule.enabled = payload.enabled
    if payload.severity is not None:
        rule.severity = payload.severity.value
    if payload.cooldown_seconds is not None:
        rule.cooldown_seconds = payload.cooldown_seconds
    rule.updated_at = clock.now_utc()
    await db.flush()
    return _to_rule_summary(rule)


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_rule(
    rule_id: UUID,
    request: Request,
    user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    """Delete own alert rule."""
    verify_same_origin(request)
    rule = await db.get(AlertRule, rule_id)
    if rule is None or rule.user_id != user.id:
        raise AppError(
            code="ALERT_RULE_NOT_FOUND",
            message="Alert rule not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    await db.delete(rule)
    await db.flush()


@router.get("/events", response_model=AlertEventListResponse)
async def list_events(
    severity: AlertSeverity | None = Query(default=None),
    event_status: AlertStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    cursor: UUID | None = Query(default=None),
    user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> AlertEventListResponse:
    """Cursor-paginated alert history scoped strictly to the authenticated user."""
    stmt = select(AlertEvent).where(AlertEvent.user_id == user.id).order_by(AlertEvent.id.desc())
    if severity is not None:
        stmt = stmt.where(AlertEvent.severity == severity.value)
    if event_status is not None:
        stmt = stmt.where(AlertEvent.status == event_status.value)
    if cursor is not None:
        stmt = stmt.where(AlertEvent.id < cursor)

    rows = list((await db.execute(stmt.limit(limit + 1))).scalars().all())
    next_cursor: str | None = None
    if len(rows) > limit:
        next_cursor = str(rows[limit - 1].id)
        rows = rows[:limit]

    return AlertEventListResponse(
        items=[_to_event_summary(e) for e in rows],
        next_cursor=next_cursor,
    )


@router.post("/events/{event_id}/acknowledge", response_model=AlertEventSummary)
async def acknowledge_event(
    event_id: UUID,
    request: Request,
    user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> AlertEventSummary:
    """Mark own alert event as acknowledged."""
    verify_same_origin(request)
    clock: MarketClock = request.app.state.clock
    event = await db.get(AlertEvent, event_id)
    if event is None or event.user_id != user.id:
        raise AppError(
            code="ALERT_EVENT_NOT_FOUND",
            message="Alert event not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    event.acknowledged_at = clock.now_utc()
    await db.flush()
    return _to_event_summary(event)


@router.post("/channels/telegram/config", response_model=dict[str, Literal[True]])
async def configure_telegram(
    payload: TelegramConfigRequest,
    request: Request,
    user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Literal[True]]:
    """Store encrypted per-user Telegram bot token and chat_id (never echoed back)."""
    verify_same_origin(request)
    settings: Settings = request.app.state.settings
    clock: MarketClock = request.app.state.clock
    request_id = str(getattr(request.state, "request_id", ""))
    cipher = VaultCipher(settings.quant_vault_master_key.get_secret_value())

    await store_telegram_credentials(
        db=db,
        cipher=cipher,
        clock=clock,
        user_id=user.id,
        bot_token=payload.bot_token.strip(),
        chat_id=payload.chat_id.strip(),
    )
    await record_audit_event(
        db=db,
        clock=clock,
        event_type="alerts.telegram_configured",
        actor_user_id=user.id,
        request_id=request_id,
        payload={"channel": "telegram"},
        source="quant_api.alerts",
    )
    return {"configured": True}


@router.post("/channels/telegram/test", response_model=TelegramTestResponse)
async def test_telegram(
    request: Request,
    user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> TelegramTestResponse:
    """Send a test notification to the user's configured Telegram chat."""
    verify_same_origin(request)
    settings: Settings = request.app.state.settings
    cipher = VaultCipher(settings.quant_vault_master_key.get_secret_value())
    creds = await load_telegram_credentials(db=db, cipher=cipher, user_id=user.id)
    if creds is None:
        raise AppError(
            code="TELEGRAM_NOT_CONFIGURED",
            message="Configure Telegram bot credentials before sending a test alert.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    bot_token, chat_id = creds
    delivered, err = await send_telegram_message(
        bot_token=bot_token,
        chat_id=chat_id,
        text="Quant AI — Smart Alerts Telegram channel verified.",
    )
    return TelegramTestResponse(delivered=delivered, error=err)
