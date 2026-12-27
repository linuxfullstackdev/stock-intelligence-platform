"""FastAPI dependencies for fail-closed Bearer authentication and RBAC role checks."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from sip_platform.core.config import Settings
from sip_platform.core.dependencies import DbSessionDep
from sip_platform.core.exceptions import AuthenticationError, AuthorizationError
from sip_platform.domains.accounts_ops.contracts import UserPrincipalContract, UserRole
from sip_platform.domains.accounts_ops.service import AccountsOpsService

_BEARER_SCHEME = HTTPBearer(auto_error=False)
_ACCOUNTS_SERVICE = AccountsOpsService()


def get_runtime_settings(request: Request) -> Settings:
    """Resolve app Settings attached to FastAPI application state."""
    return request.app.state.settings  # type: ignore[no-any-return]


RuntimeSettingsDep = Annotated[Settings, Depends(get_runtime_settings)]
BearerCredentialsDep = Annotated[HTTPAuthorizationCredentials | None, Depends(_BEARER_SCHEME)]


def get_current_principal(
    credentials: BearerCredentialsDep,
    session: DbSessionDep,
    settings: RuntimeSettingsDep,
) -> UserPrincipalContract:
    """Validate Bearer JWT token and return authenticated active UserPrincipalContract."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Bearer authentication credentials are required.")
    return _ACCOUNTS_SERVICE.resolve_principal(session, credentials.credentials, settings)


CurrentPrincipalDep = Annotated[UserPrincipalContract, Depends(get_current_principal)]


def require_roles(
    *required_roles: UserRole,
) -> Callable[[UserPrincipalContract], UserPrincipalContract]:
    """Dependency enforcing that the authenticated user holds at least one required role."""

    def _checker(principal: CurrentPrincipalDep) -> UserPrincipalContract:
        if not any(_ACCOUNTS_SERVICE.has_role(principal, role) for role in required_roles):
            raise AuthorizationError("Insufficient permissions for this operation.")
        return principal

    return _checker
