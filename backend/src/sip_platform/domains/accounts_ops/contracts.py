"""Accounts, RBAC, and operational audit public contracts (Phase 1 B4 & Phase 10 M1)."""

from enum import StrEnum
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict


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


class AccountsOpsPort(Protocol):
    """Boundary interface implemented by accounts_ops for auth/RBAC verification (B4)."""

    def has_role(self, principal: UserPrincipalContract, role: UserRole) -> bool:
        """Check whether principal carries the required role."""
        ...
