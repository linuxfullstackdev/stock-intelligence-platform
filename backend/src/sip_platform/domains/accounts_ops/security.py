"""Argon2id password hashing and PyJWT access-token helpers (no custom crypto)."""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from jwt import InvalidTokenError

from sip_platform.core.config import Settings
from sip_platform.core.exceptions import AuthenticationError, ValidationError
from sip_platform.domains.accounts_ops.contracts import UserPrincipalContract, UserRole

_PASSWORD_HASHER = PasswordHasher()
MIN_JWT_SECRET_BYTES = 32


def _require_jwt_secret(settings: Settings) -> str:
    if settings.jwt_secret_key is None:
        raise AuthenticationError("SIP_JWT_SECRET_KEY is not configured.")
    secret = settings.jwt_secret_key.get_secret_value()
    if len(secret.encode("utf-8")) < MIN_JWT_SECRET_BYTES:
        raise ValidationError(
            f"SIP_JWT_SECRET_KEY must be at least {MIN_JWT_SECRET_BYTES} bytes."
        )
    return secret


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _PASSWORD_HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a password against an Argon2id hash in constant time."""
    try:
        return bool(_PASSWORD_HASHER.verify(password_hash, plain_password))
    except (VerifyMismatchError, InvalidHashError):
        return False


def generate_refresh_token() -> str:
    """Generate a cryptographically random opaque refresh token."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(raw_token: str) -> str:
    """Derive SHA-256 hex digest of a refresh token before database storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def encode_access_token(principal: UserPrincipalContract, settings: Settings) -> str:
    """Issue a signed JWT access token carrying user ID and role claims."""
    secret = _require_jwt_secret(settings)
    now = datetime.now(tz=UTC)
    exp = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, object] = {
        "sub": str(principal.user_id),
        "roles": [role.value for role in principal.roles],
        "iss": settings.jwt_issuer,
        "jti": str(uuid4()),
        "token_type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> UUID:
    """Verify JWT signature, expiry, issuer, and token_type, returning subject user_id."""
    secret = _require_jwt_secret(settings)
    try:
        decoded = jwt.decode(
            token,
            secret,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            options={"require": ["sub", "exp", "iat", "iss", "token_type"]},
        )
    except InvalidTokenError as exc:
        raise AuthenticationError("Invalid or expired access token.") from exc

    if decoded.get("token_type") != "access":
        raise AuthenticationError("Invalid token type.")

    try:
        return UUID(str(decoded["sub"]))
    except ValueError as exc:
        raise AuthenticationError("Malformed token subject.") from exc


def validate_roles_subset(roles: tuple[UserRole, ...]) -> tuple[UserRole, ...]:
    """Deduplicate and preserve valid role entries."""
    seen: list[UserRole] = []
    for role in roles:
        if role not in seen:
            seen.append(role)
    return tuple(seen)
