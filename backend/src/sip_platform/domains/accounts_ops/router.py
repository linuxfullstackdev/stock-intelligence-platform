"""Accounts & Operations FastAPI router: auth, RBAC, and profile endpoints (SIP-20 / B4)."""

from uuid import UUID

from fastapi import Depends, Response, status
from sqlalchemy.orm import Session

from sip_platform.core.config import Settings
from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.accounts_ops.contracts import (
    AdminUserUpdateRequest,
    AuthSessionResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPairResponse,
    UserPrincipalContract,
    UserProfileResponse,
    UserRole,
)
from sip_platform.domains.accounts_ops.dependencies import (
    get_current_principal,
    get_db_session,
    get_runtime_settings,
    require_roles,
)
from sip_platform.domains.accounts_ops.service import AccountsOpsService

_SERVICE = AccountsOpsService()
router = build_domain_status_router("accounts_ops", AccountsOpsService)


@router.post(
    "/auth/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="accounts_register",
)
def register(
    payload: RegisterRequest,
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_runtime_settings),
) -> AuthSessionResponse:
    """Register bootstrap owner or least-privilege user when public registration is enabled."""
    return _SERVICE.register_user(session, payload, settings)


@router.post(
    "/auth/login",
    response_model=AuthSessionResponse,
    operation_id="accounts_login",
)
def login(
    payload: LoginRequest,
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_runtime_settings),
) -> AuthSessionResponse:
    """Authenticate email/password credentials and return JWT + refresh token pair."""
    return _SERVICE.login(session, payload, settings)


@router.post(
    "/auth/refresh",
    response_model=TokenPairResponse,
    operation_id="accounts_refresh",
)
def refresh_tokens(
    payload: RefreshRequest,
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_runtime_settings),
) -> TokenPairResponse:
    """Rotate refresh token cleanly (rejects expired or already-used tokens)."""
    return _SERVICE.refresh_session(session, payload.refresh_token, settings)


@router.post(
    "/auth/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="accounts_logout",
)
def logout(
    payload: RefreshRequest,
    session: Session = Depends(get_db_session),
) -> Response:
    """Revoke submitted refresh token."""
    _SERVICE.logout(session, payload.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/me",
    response_model=UserProfileResponse,
    operation_id="accounts_get_me",
)
def get_my_profile(
    principal: UserPrincipalContract = Depends(get_current_principal),
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_runtime_settings),
) -> UserProfileResponse:
    """Return authenticated user profile."""
    return _SERVICE.get_profile(session, principal.user_id, settings)


@router.patch(
    "/me",
    response_model=UserProfileResponse,
    operation_id="accounts_update_me",
)
def update_my_profile(
    payload: ProfileUpdateRequest,
    principal: UserPrincipalContract = Depends(get_current_principal),
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_runtime_settings),
) -> UserProfileResponse:
    """Update authenticated user's display name and preferences."""
    return _SERVICE.update_profile(session, principal.user_id, payload, settings)


@router.get(
    "/admin/users",
    response_model=list[UserProfileResponse],
    operation_id="accounts_admin_list_users",
)
def admin_list_users(
    _admin: UserPrincipalContract = Depends(require_roles(UserRole.ADMIN)),
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_runtime_settings),
) -> list[UserProfileResponse]:
    """List all user accounts (admin role required)."""
    return list(_SERVICE.list_users(session, settings))


@router.patch(
    "/admin/users/{user_id}/roles",
    response_model=UserProfileResponse,
    operation_id="accounts_admin_update_user",
)
def admin_update_user(
    user_id: UUID,
    payload: AdminUserUpdateRequest,
    admin: UserPrincipalContract = Depends(require_roles(UserRole.ADMIN)),
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_runtime_settings),
) -> UserProfileResponse:
    """Update user roles or active flag (admin role required)."""
    return _SERVICE.admin_update_user(
        session,
        actor_user_id=admin.user_id,
        target_user_id=user_id,
        payload=payload,
        settings=settings,
    )
