"""FastAPI authentication, RBAC, and CSRF origin-verification dependencies."""

from collections.abc import AsyncIterator, Callable, Coroutine
from typing import Any

from fastapi import Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.sessions import resolve_active_session
from quant_api.cache.redis import RedisManager
from quant_api.config import Settings
from quant_api.db.models import User, UserSession
from quant_api.db.session import DatabaseManager
from quant_api.errors import AppError
from quant_core.clock import MarketClock
from quant_core.enums import Role


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Yield a managed AsyncSession committing on success and rolling back on error."""
    db_manager: DatabaseManager = request.app.state.db_manager
    async for session in db_manager.session():
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def verify_same_origin(request: Request) -> None:
    """Enforce Origin header allowlist on mutating browser requests (CSRF defense)."""
    origin = request.headers.get("Origin")
    if not origin:
        return
    settings: Settings = request.app.state.settings
    if origin not in settings.quant_cors_origins:
        raise AppError(
            code="CSRF_ORIGIN_MISMATCH",
            message="Cross-origin mutating request rejected.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


async def get_current_session(
    request: Request,
    db: AsyncSession = Depends(get_db_session),
) -> tuple[UserSession, User]:
    """Authenticate the caller from the HttpOnly session cookie."""
    settings: Settings = request.app.state.settings
    redis_manager: RedisManager = request.app.state.redis_manager
    clock: MarketClock = request.app.state.clock

    raw_token = request.cookies.get(settings.quant_session_cookie_name)
    if not raw_token:
        raise AppError(
            code="UNAUTHENTICATED",
            message="Authentication is required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    resolved = await resolve_active_session(
        db=db,
        redis_manager=redis_manager,
        clock=clock,
        raw_token=raw_token,
    )
    if resolved is None:
        raise AppError(
            code="SESSION_INVALID",
            message="Session is invalid, expired, or revoked.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return resolved


async def require_authenticated(
    resolved: tuple[UserSession, User] = Depends(get_current_session),
) -> User:
    """Return the authenticated active User."""
    return resolved[1]


def require_role(
    *allowed_roles: Role,
) -> Callable[..., Coroutine[Any, Any, User]]:
    """Build a FastAPI dependency enforcing server-side RBAC."""
    allowed_values = {role.value for role in allowed_roles}

    async def _guard(user: User = Depends(require_authenticated)) -> User:
        if user.role not in allowed_values:
            raise AppError(
                code="FORBIDDEN",
                message="You do not have permission to perform this action.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return user

    return _guard
