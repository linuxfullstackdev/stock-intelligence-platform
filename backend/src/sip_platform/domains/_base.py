"""Shared base contracts and uniform FastAPI status-router builder for domain skeletons."""

from collections.abc import Callable
from typing import Protocol

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from sip_platform.core.layers import DataLayer, get_domain_descriptor


class DomainStatusResponse(BaseModel):
    """Uniform module health/boundary metadata returned by skeleton domain routers."""

    model_config = ConfigDict(frozen=True)

    domain: str
    display_name: str
    phase: int
    status: str
    data_layers: tuple[DataLayer, ...]
    has_external_adapters: bool
    summary: str


class DomainServicePort(Protocol):
    """Common status contract exposed by every modular monolith domain service."""

    def describe(self) -> DomainStatusResponse:
        """Return module boundary metadata and readiness status."""
        ...


class BaseDomainService:
    """Reusable domain service base reporting registered boundary metadata."""

    domain_key: str
    implementation_status: str = "skeleton"

    def describe(self) -> DomainStatusResponse:
        descriptor = get_domain_descriptor(self.domain_key)
        return DomainStatusResponse(
            domain=descriptor.key,
            display_name=descriptor.display_name,
            phase=descriptor.phase,
            status=self.implementation_status,
            data_layers=descriptor.data_layers,
            has_external_adapters=descriptor.has_external_adapters,
            summary=descriptor.summary,
        )


def build_domain_status_router(
    domain_key: str,
    service_factory: Callable[[], DomainServicePort],
) -> APIRouter:
    """Create a typed APIRouter exposing `/status` for one modular monolith domain."""
    descriptor = get_domain_descriptor(domain_key)
    router = APIRouter(prefix=f"/{descriptor.key}", tags=[descriptor.display_name])

    @router.get("/status", response_model=DomainStatusResponse, operation_id=f"{domain_key}_status")
    def get_domain_status() -> DomainStatusResponse:
        return service_factory().describe()

    return router
