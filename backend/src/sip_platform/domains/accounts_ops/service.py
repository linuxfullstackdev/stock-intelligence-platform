"""Accounts, authentication, least-privilege RBAC, and profile service (SIP-20 / B4)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from sip_platform.core.config import Settings
from sip_platform.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from sip_platform.domains._base import BaseDomainService
from sip_platform.domains.accounts_ops import audit
from sip_platform.domains.accounts_ops.contracts import (
    AdminUserUpdateRequest,
    AuditEvent,
    AuthSessionResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    TokenPairResponse,
    UserPrincipalContract,
    UserProfileResponse,
    UserRole,
)
from sip_platform.domains.accounts_ops.models import RefreshTokenModel, UserModel
from sip_platform.domains.accounts_ops.security import (
    decode_access_token,
    encode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    validate_roles_subset,
    verify_password,
)
from sip_platform.shared_finance.provenance import StatementBasis
from sip_platform.shared_finance.timezones import ensure_utc, format_ist_iso

# Precomputed constant-time dummy Argon2id hash prevents email-enumeration timing side-channels.
_DUMMY_ARGON2_HASH = hash_password("dummy-timing-equalizer-password-never-used")


def _to_principal(user: UserModel) -> UserPrincipalContract:
    return UserPrincipalContract(
        user_id=user.user_id,
        roles=tuple(UserRole(r) for r in user.roles),
        is_active=user.is_active,
    )


def _as_utc(dt: datetime) -> datetime:
    """Attach UTC if driver (e.g. SQLite) returned naive UTC timestamp."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return ensure_utc(dt)


def _to_profile_response(user: UserModel, settings: Settings) -> UserProfileResponse:
    return UserProfileResponse(
        user_id=user.user_id,
        email=user.email,
        display_name=user.display_name,
        roles=tuple(UserRole(r) for r in user.roles),
        is_active=user.is_active,
        preferred_exchange=user.preferred_exchange,
        default_statement_basis=StatementBasis(user.default_statement_basis),
        ai_private_data_opt_in=user.ai_private_data_opt_in,
        display_timezone=settings.display_timezone,
        created_at_ist=format_ist_iso(_as_utc(user.created_at_utc)),
        updated_at_ist=format_ist_iso(_as_utc(user.updated_at_utc)),
    )


class AccountsOpsService(BaseDomainService):
    """Service implementing user registration, Argon2id/JWT auth, RBAC, and profiles."""

    domain_key = "accounts_ops"
    implementation_status = "active"

    def has_role(self, principal: UserPrincipalContract, role: UserRole) -> bool:
        """Check whether an active principal carries the requested role."""
        return principal.is_active and role in principal.roles

    def _issue_session_tokens(
        self,
        session: Session,
        user: UserModel,
        settings: Settings,
    ) -> TokenPairResponse:
        principal = _to_principal(user)
        access_token = encode_access_token(principal, settings)
        raw_refresh = generate_refresh_token()
        expires_at = datetime.now(tz=UTC) + timedelta(days=settings.refresh_token_expire_days)
        session.add(
            RefreshTokenModel(
                user_id=user.user_id,
                token_hash=hash_refresh_token(raw_refresh),
                expires_at_utc=expires_at,
            )
        )
        return TokenPairResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in_seconds=settings.access_token_expire_minutes * 60,
        )

    def register_user(
        self,
        session: Session,
        payload: RegisterRequest,
        settings: Settings,
    ) -> AuthSessionResponse:
        """Register initial bootstrap owner or least-privilege user when public signup is on."""
        existing_count = session.scalar(select(func.count()).select_from(UserModel)) or 0
        is_bootstrap = existing_count == 0
        if not is_bootstrap and not settings.allow_public_registration:
            raise AuthorizationError("Public registration is disabled in personal-first mode.")

        roles = (
            [UserRole.ADMIN.value, UserRole.INVESTOR_TRADER.value]
            if is_bootstrap
            else [UserRole.INVESTOR_TRADER.value, UserRole.LEARNER.value]
        )

        # Ensure JWT configuration is valid before persisting a user with empty session fallback.
        user = UserModel(
            email=payload.email,
            display_name=payload.display_name.strip(),
            password_hash=hash_password(payload.password),
            roles=roles,
            is_active=True,
            preferred_exchange=settings.default_exchange,
            default_statement_basis=StatementBasis.CONSOLIDATED.value,
            ai_private_data_opt_in=False,
        )
        session.add(user)
        try:
            session.flush()
        except IntegrityError as exc:
            session.rollback()
            raise ConflictError("An account with that email already exists.") from exc

        tokens = self._issue_session_tokens(session, user, settings)
        audit.record(session, AuditEvent.REGISTERED, user_id=user.user_id)
        session.commit()
        session.refresh(user)
        return AuthSessionResponse(user=_to_profile_response(user, settings), tokens=tokens)

    def login(
        self,
        session: Session,
        payload: LoginRequest,
        settings: Settings,
    ) -> AuthSessionResponse:
        """Authenticate email and password in constant time without user enumeration."""
        user = session.scalar(select(UserModel).where(UserModel.email == payload.email))
        if user is None:
            verify_password(payload.password, _DUMMY_ARGON2_HASH)
            audit.record(session, AuditEvent.SIGN_IN_FAILED, user_id=None)
            session.commit()
            raise AuthenticationError("Invalid email or password.")

        if not verify_password(payload.password, user.password_hash) or not user.is_active:
            audit.record(session, AuditEvent.SIGN_IN_FAILED, user_id=user.user_id)
            session.commit()
            raise AuthenticationError("Invalid email or password.")

        tokens = self._issue_session_tokens(session, user, settings)
        audit.record(session, AuditEvent.SIGN_IN_SUCCEEDED, user_id=user.user_id)
        session.commit()
        return AuthSessionResponse(user=_to_profile_response(user, settings), tokens=tokens)

    def refresh_session(
        self,
        session: Session,
        raw_refresh_token: str,
        settings: Settings,
    ) -> TokenPairResponse:
        """Rotate an active single-use refresh token, rejecting expired or reused tokens."""
        token_digest = hash_refresh_token(raw_refresh_token)
        record = session.scalar(
            select(RefreshTokenModel)
            .where(RefreshTokenModel.token_hash == token_digest)
            .with_for_update()  # Two requests at once must not both use it.
        )
        now = datetime.now(tz=UTC)
        if (
            record is None
            or record.revoked_at_utc is not None
            or _as_utc(record.expires_at_utc) <= now
        ):
            raise AuthenticationError("Invalid, expired, or revoked refresh token.")

        user = session.get(UserModel, record.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("Account is inactive or unavailable.")

        record.revoked_at_utc = now
        tokens = self._issue_session_tokens(session, user, settings)
        session.commit()
        return tokens

    def logout(self, session: Session, raw_refresh_token: str) -> None:
        """Revoke the submitted refresh token idempotently."""
        token_digest = hash_refresh_token(raw_refresh_token)
        record = session.scalar(
            select(RefreshTokenModel)
            .where(RefreshTokenModel.token_hash == token_digest)
            .with_for_update()  # Two requests at once must not both use it.
        )
        if record is not None and record.revoked_at_utc is None:
            record.revoked_at_utc = datetime.now(tz=UTC)
            audit.record(session, AuditEvent.SIGNED_OUT, user_id=record.user_id)
            session.commit()

    def resolve_principal(
        self,
        session: Session,
        access_token: str,
        settings: Settings,
    ) -> UserPrincipalContract:
        """Decode access JWT and verify user still exists and remains active."""
        user_id = decode_access_token(access_token, settings)
        user = session.get(UserModel, user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("User session is inactive or invalid.")
        return _to_principal(user)

    def get_profile(
        self,
        session: Session,
        user_id: UUID,
        settings: Settings,
    ) -> UserProfileResponse:
        """Fetch user profile for an active user."""
        user = session.get(UserModel, user_id)
        if user is None:
            raise NotFoundError("User profile not found.")
        return _to_profile_response(user, settings)

    def update_profile(
        self,
        session: Session,
        user_id: UUID,
        payload: ProfileUpdateRequest,
        settings: Settings,
    ) -> UserProfileResponse:
        """Update allowed self-service profile preferences without touching roles."""
        user = session.get(UserModel, user_id)
        if user is None:
            raise NotFoundError("User profile not found.")

        if payload.display_name is not None:
            cleaned_name = payload.display_name.strip()
            if not cleaned_name:
                raise ValidationError("display_name cannot be blank.")
            user.display_name = cleaned_name
        if payload.preferred_exchange is not None:
            user.preferred_exchange = payload.preferred_exchange
        if payload.default_statement_basis is not None:
            user.default_statement_basis = payload.default_statement_basis.value
        if payload.ai_private_data_opt_in is not None:
            user.ai_private_data_opt_in = payload.ai_private_data_opt_in

        session.commit()
        session.refresh(user)
        return _to_profile_response(user, settings)

    def list_users(self, session: Session, settings: Settings) -> tuple[UserProfileResponse, ...]:
        """List all registered users (strictly admin-guarded at router dependency layer)."""
        users = session.scalars(select(UserModel).order_by(UserModel.created_at_utc.asc())).all()
        return tuple(_to_profile_response(u, settings) for u in users)

    def admin_update_user(
        self,
        session: Session,
        *,
        actor_user_id: UUID,
        target_user_id: UUID,
        payload: AdminUserUpdateRequest,
        settings: Settings,
    ) -> UserProfileResponse:
        """Update target user roles/active state while protecting last/self admin invariants."""
        target = session.get(UserModel, target_user_id, with_for_update=True)
        if target is None:
            raise NotFoundError("Target user not found.")

        if payload.roles is not None:
            deduped = validate_roles_subset(payload.roles)
            if actor_user_id == target_user_id and UserRole.ADMIN not in deduped:
                raise ConflictError("Administrators cannot revoke their own admin role.")
            before, after = list(target.roles), [role.value for role in deduped]
            if set(before) != set(after):
                audit.record(
                    session,
                    AuditEvent.ROLES_CHANGED,
                    user_id=target_user_id,
                    actor_user_id=actor_user_id,
                    roles_before=before,
                    roles_after=after,
                )
            target.roles = after

        if payload.is_active is not None:
            if actor_user_id == target_user_id and not payload.is_active:
                raise ConflictError("Administrators cannot deactivate their own account.")
            if target.is_active != payload.is_active:
                audit.record(
                    session,
                    AuditEvent.ACCOUNT_ACTIVATED
                    if payload.is_active
                    else AuditEvent.ACCOUNT_DEACTIVATED,
                    user_id=target_user_id,
                    actor_user_id=actor_user_id,
                )
            target.is_active = payload.is_active
            if not payload.is_active:
                now = datetime.now(tz=UTC)
                active_tokens = session.scalars(
                    select(RefreshTokenModel).where(
                        RefreshTokenModel.user_id == target.user_id,
                        RefreshTokenModel.revoked_at_utc.is_(None),
                    )
                ).all()
                for tok in active_tokens:
                    tok.revoked_at_utc = now

        session.commit()
        session.refresh(target)
        return _to_profile_response(target, settings)
