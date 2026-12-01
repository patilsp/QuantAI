"""Owner-only user provisioning and RBAC management endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from quant_core.clock import MarketClock
from quant_core.enums import Role, UserStatus
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.dependencies import (
    get_db_session,
    require_role,
    verify_same_origin,
)
from quant_api.auth.passwords import hash_password
from quant_api.auth.sessions import record_audit_event
from quant_api.db.models import User, UserProfile
from quant_api.errors import AppError
from quant_api.schemas.auth import (
    AdminCreateUserRequest,
    AdminUpdateUserRequest,
    AdminUserListResponse,
    UserSummary,
)

router = APIRouter(prefix="/admin/users", tags=["admin-users"])

_require_owner = require_role(Role.OWNER_ADMIN)


def _to_summary(user: User) -> UserSummary:
    return UserSummary(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=Role(user.role),
        status=UserStatus(user.status),
        created_at=user.created_at,
    )


@router.get("", response_model=AdminUserListResponse)
async def list_users(
    limit: int = Query(default=25, ge=1, le=200),
    cursor: UUID | None = Query(default=None),
    _owner: User = Depends(_require_owner),
    db: AsyncSession = Depends(get_db_session),
) -> AdminUserListResponse:
    """Cursor-paginated user directory (owner_admin only)."""
    stmt = select(User).order_by(User.id.asc()).limit(limit + 1)
    if cursor is not None:
        stmt = stmt.where(User.id > cursor)

    rows = list((await db.execute(stmt)).scalars().all())
    next_cursor: str | None = None
    if len(rows) > limit:
        next_cursor = str(rows[limit - 1].id)
        rows = rows[:limit]

    return AdminUserListResponse(
        items=[_to_summary(u) for u in rows],
        next_cursor=next_cursor,
    )


@router.post("", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: AdminCreateUserRequest,
    request: Request,
    owner: User = Depends(_require_owner),
    db: AsyncSession = Depends(get_db_session),
) -> UserSummary:
    """Provision a trusted user account (owner_admin only)."""
    verify_same_origin(request)
    clock: MarketClock = request.app.state.clock
    request_id = str(getattr(request.state, "request_id", ""))
    normalized_email = payload.email.strip().lower()

    existing = (
        await db.execute(select(User).where(User.email == normalized_email))
    ).scalar_one_or_none()
    if existing is not None:
        raise AppError(
            code="USER_ALREADY_EXISTS",
            message="A user with this email already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )

    now_utc = clock.now_utc()
    user = User(
        email=normalized_email,
        display_name=payload.display_name.strip(),
        role=payload.role.value,
        status=UserStatus.ACTIVE.value,
        password_hash=hash_password(payload.initial_password),
        created_at=now_utc,
        updated_at=now_utc,
    )
    db.add(user)
    await db.flush()

    db.add(
        UserProfile(
            user_id=user.id,
            initial_capital_inr=payload.initial_capital_inr,
            timezone="Asia/Kolkata",
            notification_prefs_json={},
            updated_at=now_utc,
        )
    )
    await record_audit_event(
        db=db,
        clock=clock,
        event_type="admin.user_created",
        actor_user_id=owner.id,
        request_id=request_id,
        payload={"target_user_id": str(user.id), "role": user.role},
        source="quant_api.admin",
    )
    return _to_summary(user)


@router.patch("/{user_id}", response_model=UserSummary)
async def update_user(
    user_id: UUID,
    payload: AdminUpdateUserRequest,
    request: Request,
    owner: User = Depends(_require_owner),
    db: AsyncSession = Depends(get_db_session),
) -> UserSummary:
    """Update a user's role or status (owner_admin only)."""
    verify_same_origin(request)
    clock: MarketClock = request.app.state.clock
    request_id = str(getattr(request.state, "request_id", ""))

    target = await db.get(User, user_id)
    if target is None:
        raise AppError(
            code="USER_NOT_FOUND",
            message="User not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if target.id == owner.id and payload.status == UserStatus.SUSPENDED:
        raise AppError(
            code="CANNOT_SUSPEND_SELF",
            message="Owner admin cannot suspend their own account.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    changes: dict[str, str] = {}
    if payload.role is not None:
        target.role = payload.role.value
        changes["role"] = target.role
    if payload.status is not None:
        target.status = payload.status.value
        changes["status"] = target.status
    target.updated_at = clock.now_utc()
    await db.flush()

    await record_audit_event(
        db=db,
        clock=clock,
        event_type="admin.user_updated",
        actor_user_id=owner.id,
        request_id=request_id,
        payload={"target_user_id": str(target.id), "changes": changes},
        source="quant_api.admin",
    )
    return _to_summary(target)
