"""Accounts & Operations service skeleton (implementation scoped to B4 / M1)."""

from sip_platform.domains._base import BaseDomainService
from sip_platform.domains.accounts_ops.contracts import UserPrincipalContract, UserRole


class AccountsOpsService(BaseDomainService):
    """Skeleton service boundary for authentication, RBAC, and audit operations."""

    domain_key = "accounts_ops"

    def has_role(self, principal: UserPrincipalContract, role: UserRole) -> bool:
        return principal.is_active and role in principal.roles
