"""Idempotent CLI to provision the primary owner_admin account.

Usage:
    py -3.12 -m quant_api.cli.provision_owner --email owner@example.in --display-name "Owner"
    py -3.12 -m quant_api.cli.provision_owner --from-env
"""

import argparse
import asyncio
import getpass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from quant_api.auth.passwords import hash_password
from quant_api.auth.sessions import record_audit_event
from quant_api.config import Settings, get_settings
from quant_api.db.models import User, UserProfile
from quant_api.db.session import create_db_manager
from quant_core.clock import SystemClock
from quant_core.enums import Role, UserStatus


async def provision_owner_user(
    *,
    db: AsyncSession,
    email: str,
    display_name: str,
    password: str,
    initial_capital_inr: Decimal = Decimal("100000.00"),
) -> tuple[User, bool]:
    """Idempotently create or return the primary owner_admin account.

    Returns (user, created_flag).
    """
    normalized_email = email.strip().lower()
    existing = (
        await db.execute(select(User).where(User.email == normalized_email))
    ).scalar_one_or_none()
    if existing is not None:
        return existing, False

    clock = SystemClock()
    now_utc = clock.now_utc()
    owner = User(
        email=normalized_email,
        display_name=display_name.strip(),
        role=Role.OWNER_ADMIN.value,
        status=UserStatus.ACTIVE.value,
        password_hash=hash_password(password),
        created_at=now_utc,
        updated_at=now_utc,
    )
    db.add(owner)
    await db.flush()

    db.add(
        UserProfile(
            user_id=owner.id,
            initial_capital_inr=initial_capital_inr,
            timezone="Asia/Kolkata",
            notification_prefs_json={},
            updated_at=now_utc,
        )
    )
    await record_audit_event(
        db=db,
        clock=clock,
        event_type="cli.owner_provisioned",
        actor_user_id=owner.id,
        request_id=None,
        payload={"email": normalized_email},
        source="quant_api.cli",
    )
    return owner, True


async def bootstrap_owner_from_settings(
    *,
    db: AsyncSession,
    settings: Settings,
) -> tuple[User | None, bool]:
    """Provision the owner_admin account if bootstrap env vars are configured.

    Returns (user, created_flag), or (None, False) when bootstrap env vars are unset.
    """
    raw_email = (settings.quant_bootstrap_owner_email or "").strip()
    raw_password = (
        settings.quant_bootstrap_owner_password.get_secret_value()
        if settings.quant_bootstrap_owner_password is not None
        else ""
    )
    if not raw_email or not raw_password:
        return None, False

    display_name = settings.quant_bootstrap_owner_name.strip() or "Owner"
    return await provision_owner_user(
        db=db,
        email=raw_email,
        display_name=display_name,
        password=raw_password,
        initial_capital_inr=settings.quant_initial_capital_inr,
    )


async def _run_cli(email: str, display_name: str, password: str) -> None:
    settings = get_settings()
    db_manager = create_db_manager(settings)
    try:
        async for session in db_manager.session():
            user, created = await provision_owner_user(
                db=session,
                email=email,
                display_name=display_name,
                password=password,
                initial_capital_inr=settings.quant_initial_capital_inr,
            )
            await session.commit()
            verb = "Created" if created else "Already exists"
            print(f"{verb}: {user.email} ({user.role}, id={user.id})")
    finally:
        await db_manager.dispose()


async def _run_from_env() -> None:
    settings = get_settings()
    raw_email = (settings.quant_bootstrap_owner_email or "").strip()
    raw_password = (
        settings.quant_bootstrap_owner_password.get_secret_value()
        if settings.quant_bootstrap_owner_password is not None
        else ""
    )
    if not raw_email or not raw_password:
        return

    db_manager = create_db_manager(settings)
    try:
        async for session in db_manager.session():
            user, created = await bootstrap_owner_from_settings(db=session, settings=settings)
            await session.commit()
            if user is not None:
                verb = "Created" if created else "Already exists"
                print(f"{verb}: {user.email} ({user.role}, id={user.id})")
    finally:
        await db_manager.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision the Quant AI owner_admin user.")
    parser.add_argument(
        "--from-env",
        action="store_true",
        help="Read QUANT_BOOTSTRAP_OWNER_EMAIL / QUANT_BOOTSTRAP_OWNER_PASSWORD from env.",
    )
    parser.add_argument("--email", help="Owner email address")
    parser.add_argument("--display-name", default="Owner", help="Owner display name")
    args = parser.parse_args()

    if args.from_env:
        asyncio.run(_run_from_env())
        return

    if not args.email:
        parser.error("--email is required unless --from-env is specified.")

    password = getpass.getpass("Owner password (>=12 chars): ")
    asyncio.run(_run_cli(args.email, args.display_name, password))


if __name__ == "__main__":
    main()
