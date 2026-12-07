"""Core configuration, exceptions, and modular monolith architecture descriptors."""

from sip_platform.core.config import Settings, get_settings
from sip_platform.core.exceptions import (
    AuthorizationError,
    DomainError,
    MixedFreshnessTierError,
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
    "AuthorizationError",
    "DOMAIN_REGISTRY",
    "DataLayer",
    "DomainDescriptor",
    "DomainError",
    "MixedFreshnessTierError",
    "ProvenanceError",
    "Settings",
    "ValidationError",
    "get_domain_descriptor",
    "get_settings",
]
