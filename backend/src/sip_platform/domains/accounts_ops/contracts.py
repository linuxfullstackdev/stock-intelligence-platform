"""Accounts, RBAC, and profile public contracts (Phase 1 B4 & Phase 10 M1)."""

import re
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal, Protocol
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from sip_platform.shared_finance.provenance import StatementBasis

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_and_validate_email(raw: str) -> str:
    cleaned = raw.strip().lower()
    if len(cleaned) > 320 or not _EMAIL_PATTERN.match(cleaned):
        raise ValueError("Invalid email address format.")
    return cleaned


def _validate_password_policy(raw: str) -> str:
    if len(raw) < 12 or len(raw) > 128 or not raw.strip():
        raise ValueError("Password must be 12 to 128 characters and non-whitespace.")
    return raw


EmailAddress = Annotated[str, AfterValidator(_normalize_and_validate_email)]
StrongPassword = Annotated[str, AfterValidator(_validate_password_policy)]


class UserRole(StrEnum):
    """Canonical platform roles defined across MASTER_BLUEPRINT.md Sec 1.2 and REQ-052."""

    INVESTOR_TRADER = "investor_trader"
    LEARNER = "learner"
    AUTHOR_EDITOR = "author_editor"
    ADMIN = "admin"


class UserPrincipalContract(BaseModel):
    """Authenticated user context shared across user-owned domain boundaries."""

    model_config = ConfigDict(frozen=True)

    user_id: UUID
    roles: tuple[UserRole, ...]
    is_active: bool = True


class UserProfileResponse(BaseModel):
    """Public/self profile DTO omitting password_hash and internal credentials."""

    model_config = ConfigDict(frozen=True)

    user_id: UUID
    email: str
    display_name: str
    roles: tuple[UserRole, ...]
    is_active: bool
    preferred_exchange: str
    default_statement_basis: StatementBasis
    ai_private_data_opt_in: bool
    display_timezone: str
    created_at_ist: str
    updated_at_ist: str


class RegisterRequest(BaseModel):
    """Registration payload rejecting unexpected role/admin mass-assignment fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    email: EmailAddress
    display_name: str = Field(min_length=1, max_length=120)
    password: StrongPassword


class LoginRequest(BaseModel):
    """Email/password authentication payload."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    email: EmailAddress
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    """Refresh-token rotation or logout revocation request."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    refresh_token: str = Field(min_length=16, max_length=512)


class TokenPairResponse(BaseModel):
    """Issued access and refresh tokens (access JWT + rotatable opaque refresh token)."""

    model_config = ConfigDict(frozen=True)

    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in_seconds: int


class AuthSessionResponse(BaseModel):
    """Combined authenticated user profile and issued token pair."""

    model_config = ConfigDict(frozen=True)

    user: UserProfileResponse
    tokens: TokenPairResponse


class ProfileUpdateRequest(BaseModel):
    """Self-service profile preferences update (cannot alter roles or active status)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    preferred_exchange: Literal["NSE"] | None = None
    default_statement_basis: StatementBasis | None = None
    ai_private_data_opt_in: bool | None = None


class AdminUserUpdateRequest(BaseModel):
    """Admin-only role and activation management payload."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    roles: tuple[UserRole, ...] | None = Field(default=None, min_length=1)
    is_active: bool | None = None


class AuditEvent(StrEnum):
    """Account events kept in the security log, and the owner's decisions about price data."""

    SIGN_IN_SUCCEEDED = "SIGN_IN_SUCCEEDED"
    SIGN_IN_FAILED = "SIGN_IN_FAILED"
    SIGNED_OUT = "SIGNED_OUT"
    REGISTERED = "REGISTERED"
    ROLES_CHANGED = "ROLES_CHANGED"
    ACCOUNT_ACTIVATED = "ACCOUNT_ACTIVATED"
    ACCOUNT_DEACTIVATED = "ACCOUNT_DEACTIVATED"
    PRICE_ANSWER = "PRICE_ANSWER"


class AuditEventContract(BaseModel):
    """One log entry. `actor_user_id` is the administrator who made a change."""

    model_config = ConfigDict(frozen=True)

    event_id: UUID
    event: AuditEvent
    user_id: UUID | None
    actor_user_id: UUID | None
    roles_before: tuple[str, ...] | None
    roles_after: tuple[str, ...] | None
    occurred_at_utc: datetime


class AuditEventPage(BaseModel):
    """Bounded page of the security log, newest first."""

    model_config = ConfigDict(frozen=True)

    items: tuple[AuditEventContract, ...]
    total: int = Field(ge=0)
    limit: int
    offset: int


class AccountsOpsPort(Protocol):
    """Boundary interface implemented by accounts_ops for auth/RBAC verification (B4)."""

    def has_role(self, principal: UserPrincipalContract, role: UserRole) -> bool:
        """Check whether principal carries the required role."""
        ...
