"""Pydantic schemas for authentication, user management, and profile endpoints."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from quant_core.enums import Role, UserStatus


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class ProfileSummary(BaseModel):
    initial_capital_inr: Decimal
    timezone: str
    updated_at: datetime


class UserSummary(BaseModel):
    id: UUID
    email: str
    display_name: str
    role: Role
    status: UserStatus
    created_at: datetime


class LoginResponse(BaseModel):
    user: UserSummary
    session_expires_at: datetime


class MeResponse(BaseModel):
    user: UserSummary
    profile: ProfileSummary
    session_expires_at: datetime


class LogoutResponse(BaseModel):
    status: Literal["logged_out"] = "logged_out"


class ProfileUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    timezone: str | None = Field(default=None, min_length=2, max_length=64)
    initial_capital_inr: Decimal | None = Field(default=None, gt=Decimal("0"))


class AdminCreateUserRequest(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=120)
    role: Role = Role.VIEWER
    initial_password: str = Field(min_length=12, max_length=256)
    initial_capital_inr: Decimal = Field(default=Decimal("100000.00"), gt=Decimal("0"))

    @field_validator("role")
    @classmethod
    def restrict_admin_creation_roles(cls, value: Role) -> Role:
        if value not in {Role.OWNER_ADMIN, Role.TRADER, Role.VIEWER}:
            raise ValueError("Unsupported role.")
        return value


class AdminUpdateUserRequest(BaseModel):
    role: Role | None = None
    status: UserStatus | None = None


class AdminUserListResponse(BaseModel):
    items: list[UserSummary]
    next_cursor: str | None = None
