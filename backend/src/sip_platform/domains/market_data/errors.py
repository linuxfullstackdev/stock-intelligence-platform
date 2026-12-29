"""Market-data errors raised when a source is not allowed or not usable."""

from sip_platform.core.exceptions import DomainError


class ProviderError(DomainError):
    """Raised when a provider refuses, fails, or returns data that breaks the contract."""

    code = "provider_error"


class ProviderBusyError(ProviderError):
    """Raised when a provider refuses further calls for now. Stop calling it."""

    code = "provider_busy"


class SourceNotApprovedError(DomainError):
    """Raised when a source has no current owner approval."""

    code = "source_not_approved"
