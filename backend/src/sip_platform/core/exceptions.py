"""Domain-level error hierarchy preserving fail-closed financial and security guarantees."""


class DomainError(Exception):
    """Base exception for all domain boundary failures."""

    code: str = "domain_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ValidationError(DomainError):
    """Raised when input values violate domain type or boundary rules."""

    code = "validation_error"


class AuthorizationError(DomainError):
    """Raised when access to a protected or user-owned record is denied."""

    code = "authorization_error"


class AuthenticationError(DomainError):
    """Raised when credentials or tokens are missing, expired, invalid, or revoked."""

    code = "authentication_error"


class RateLimitedError(DomainError):
    """Raised when a caller has made too many requests and must wait."""

    code = "rate_limited"

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("Too many attempts. Please wait and try again.")
        self.retry_after_seconds = retry_after_seconds


class ConflictError(DomainError):
    """Raised when creating or updating state conflicts with an existing record."""

    code = "conflict_error"


class NotFoundError(DomainError):
    """Raised when a requested domain record does not exist."""

    code = "not_found_error"


class ProvenanceError(DomainError):
    """Raised when required source, timestamp, or licence metadata is missing or invalid."""

    code = "provenance_error"


class MixedFreshnessTierError(ProvenanceError):
    """Raised when EOD, delayed intraday, live, or synthetic series are silently combined."""

    code = "mixed_freshness_tier"
