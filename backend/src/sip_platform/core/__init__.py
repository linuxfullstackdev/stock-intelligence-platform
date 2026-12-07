"""Core configuration, exceptions, and modular monolith architecture descriptors."""

from sip_platform.core.config import Settings, get_settings
from sip_platform.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    DomainError,
    MixedFreshnessTierError,
    NotFoundError,
    ProvenanceError,
    ValidationError,
)
from sip_platform.core.layers import (
    DOMAIN_REGISTRY,
    DataLayer,
    DomainDescriptor,
    get_domain_descriptor,
)

__all__ = [
    "AuthenticationError",
    "AuthorizationError",
    "ConflictError",
    "DOMAIN_REGISTRY",
    "DataLayer",
    "DomainDescriptor",
    "DomainError",
    "MixedFreshnessTierError",
    "NotFoundError",
    "ProvenanceError",
    "Settings",
    "ValidationError",
    "get_domain_descriptor",
    "get_settings",
]
