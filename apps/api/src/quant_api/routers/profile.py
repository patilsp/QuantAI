"""Per-user profile and configurable INR capital endpoints."""

from fastapi import APIRouter, Depends, Request
from quant_core.clock import MarketClock
from quant_core.enums import Role
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.dependencies import (
    get_db_session,
    require_authenticated,
    require_role,
    verify_same_origin,
)
from quant_api.auth.sessions import record_audit_event
from quant_api.config import Settings
from quant_api.db.models import User
from quant_api.routers.auth import ensure_user_profile
from quant_api.schemas.auth import ProfileSummary, ProfileUpdateRequest

router = APIRouter(prefix="/profile", tags=["profile"])

_require_mutator = require_role(Role.OWNER_ADMIN, Role.TRADER)


@router.get("", response_model=ProfileSummary)
async def get_profile(
    request: Request,
    user: User = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db_session),
) -> ProfileSummary:
    """Read the authenticated user's own profile and configured INR capital."""
    settings: Settings = request.app.state.settings
    clock: MarketClock = request.app.state.clock
    profile = await ensure_user_profile(db, user, settings.quant_initial_capital_inr, clock)
    return ProfileSummary(
        initial_capital_inr=profile.initial_capital_inr,
        timezone=profile.timezone,
        updated_at=profile.updated_at,
    )


@router.patch("", response_model=ProfileSummary)
async def update_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    user: User = Depends(_require_mutator),
    db: AsyncSession = Depends(get_db_session),
) -> ProfileSummary:
    """Update own display name, timezone, and INR capital (owner_admin/trader only)."""
    verify_same_origin(request)
    settings: Settings = request.app.state.settings
    clock: MarketClock = request.app.state.clock
    request_id = str(getattr(request.state, "request_id", ""))

    profile = await ensure_user_profile(db, user, settings.quant_initial_capital_inr, clock)
    now_utc = clock.now_utc()
    changes: dict[str, str] = {}

    if payload.display_name is not None:
        user.display_name = payload.display_name.strip()
        user.updated_at = now_utc
        changes["display_name"] = user.display_name

    if payload.timezone is not None:
        profile.timezone = payload.timezone.strip()
        changes["timezone"] = profile.timezone

    if payload.initial_capital_inr is not None:
        profile.initial_capital_inr = payload.initial_capital_inr
        changes["initial_capital_inr"] = str(profile.initial_capital_inr)

    profile.updated_at = now_utc
    await db.flush()

    await record_audit_event(
        db=db,
        clock=clock,
        event_type="profile.updated",
        actor_user_id=user.id,
        request_id=request_id,
        payload={"changes": changes},
        source="quant_api.profile",
    )

    return ProfileSummary(
        initial_capital_inr=profile.initial_capital_inr,
        timezone=profile.timezone,
        updated_at=profile.updated_at,
    )
