"""Authentication endpoints: login, logout, and current session introspection.

No public registration or signup routes exist (enforced by governance tests).
"""

from decimal import Decimal

from fastapi import APIRouter, Depends, Request, Response, status
from quant_core.clock import MarketClock
from quant_core.enums import Role, UserStatus
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.dependencies import (
    get_current_session,
    get_db_session,
    verify_same_origin,
)
from quant_api.auth.passwords import verify_password
from quant_api.auth.rate_limit import LoginRateLimiter
from quant_api.auth.sessions import create_session, record_audit_event, revoke_session
from quant_api.cache.redis import RedisManager
from quant_api.config import Settings
from quant_api.db.models import User, UserProfile, UserSession
from quant_api.errors import AppError
from quant_api.schemas.auth import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    MeResponse,
    ProfileSummary,
    UserSummary,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_user_summary(user: User) -> UserSummary:
    return UserSummary(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=Role(user.role),
        status=UserStatus(user.status),
        created_at=user.created_at,
    )


async def ensure_user_profile(
    db: AsyncSession,
    user: User,
    default_capital: Decimal,
    clock: MarketClock,
) -> UserProfile:
    """Return existing UserProfile or initialize one with configured capital default."""
    profile = await db.get(UserProfile, user.id)
    if profile is None:
        profile = UserProfile(
            user_id=user.id,
            initial_capital_inr=default_capital,
            timezone="Asia/Kolkata",
            notification_prefs_json={},
            updated_at=clock.now_utc(),
        )
        db.add(profile)
        await db.flush()
    return profile


@router.post("/login", response_model=LoginResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
) -> LoginResponse:
    """Authenticate an owner-provisioned user and issue an HttpOnly session cookie."""
    verify_same_origin(request)
    settings: Settings = request.app.state.settings
    redis_manager: RedisManager = request.app.state.redis_manager
    clock: MarketClock = request.app.state.clock
    rate_limiter: LoginRateLimiter = request.app.state.login_rate_limiter
    request_id = str(getattr(request.state, "request_id", ""))

    normalized_email = payload.email.strip().lower()
    client_ip = request.client.host if request.client else "unknown"
    rl_key = f"{client_ip}:{normalized_email}"

    allowed = await rate_limiter.check_and_increment(redis_manager, rl_key)
    if not allowed:
        await record_audit_event(
            db=db,
            clock=clock,
            event_type="auth.rate_limited",
            actor_user_id=None,
            request_id=request_id,
            payload={"email": normalized_email, "ip": client_ip},
        )
        await db.commit()
        raise AppError(
            code="RATE_LIMITED",
            message="Too many failed login attempts. Try again later.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    user = (
        await db.execute(select(User).where(User.email == normalized_email))
    ).scalar_one_or_none()

    password_valid = verify_password(payload.password, user.password_hash if user else None)
    if user is None or not password_valid:
        await record_audit_event(
            db=db,
            clock=clock,
            event_type="auth.login_failed",
            actor_user_id=user.id if user else None,
            request_id=request_id,
            payload={"email": normalized_email},
        )
        await db.commit()
        raise AppError(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if user.status != UserStatus.ACTIVE.value:
        await record_audit_event(
            db=db,
            clock=clock,
            event_type="auth.login_blocked_inactive",
            actor_user_id=user.id,
            request_id=request_id,
            payload={"status": user.status},
        )
        await db.commit()
        raise AppError(
            code="ACCOUNT_INACTIVE",
            message="Account is not active.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    await rate_limiter.reset(redis_manager, rl_key)
    await ensure_user_profile(db, user, settings.quant_initial_capital_inr, clock)

    raw_token, session_row = await create_session(
        db=db,
        redis_manager=redis_manager,
        clock=clock,
        user=user,
        ttl_hours=settings.quant_session_ttl_hours,
        ip_address=client_ip if client_ip != "unknown" else None,
        user_agent=request.headers.get("User-Agent"),
    )

    await record_audit_event(
        db=db,
        clock=clock,
        event_type="auth.login_succeeded",
        actor_user_id=user.id,
        request_id=request_id,
        payload={"session_id": str(session_row.id)},
    )

    response.set_cookie(
        key=settings.quant_session_cookie_name,
        value=raw_token,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        max_age=settings.quant_session_ttl_hours * 3600,
        path="/",
    )

    return LoginResponse(
        user=_to_user_summary(user),
        session_expires_at=session_row.expires_at,
    )


@router.post("/logout", response_model=LogoutResponse)
async def logout(
    request: Request,
    response: Response,
    resolved: tuple[UserSession, User] = Depends(get_current_session),
    db: AsyncSession = Depends(get_db_session),
) -> LogoutResponse:
    """Revoke the active server-side session and clear the cookie."""
    verify_same_origin(request)
    settings: Settings = request.app.state.settings
    redis_manager: RedisManager = request.app.state.redis_manager
    clock: MarketClock = request.app.state.clock
    request_id = str(getattr(request.state, "request_id", ""))

    session_row, user = resolved
    await revoke_session(
        db=db,
        redis_manager=redis_manager,
        clock=clock,
        session_row=session_row,
    )
    await record_audit_event(
        db=db,
        clock=clock,
        event_type="auth.logout",
        actor_user_id=user.id,
        request_id=request_id,
        payload={"session_id": str(session_row.id)},
    )

    response.delete_cookie(
        key=settings.quant_session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
    )
    return LogoutResponse()


@router.get("/me", response_model=MeResponse)
async def get_me(
    request: Request,
    resolved: tuple[UserSession, User] = Depends(get_current_session),
    db: AsyncSession = Depends(get_db_session),
) -> MeResponse:
    """Return the authenticated user, profile, and session expiration."""
    settings: Settings = request.app.state.settings
    clock: MarketClock = request.app.state.clock
    session_row, user = resolved
    profile = await ensure_user_profile(db, user, settings.quant_initial_capital_inr, clock)
    return MeResponse(
        user=_to_user_summary(user),
        profile=ProfileSummary(
            initial_capital_inr=profile.initial_capital_inr,
            timezone=profile.timezone,
            updated_at=profile.updated_at,
        ),
        session_expires_at=session_row.expires_at,
    )
