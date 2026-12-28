"""Market Data FastAPI routers."""

from fastapi import APIRouter

from sip_platform.core.dependencies import ActorUserIdDep, DbSessionDep
from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.market_data.contracts import (
    DataSourceContract,
    SourceApprovalRequest,
)
from sip_platform.domains.market_data.registry import SourceRegistryService
from sip_platform.domains.market_data.service import MarketDataService

router = build_domain_status_router("market_data", MarketDataService)

sources_router = APIRouter(prefix="/market_data/sources", tags=["Data Sources"])
sources_admin_router = APIRouter(prefix="/market_data/sources", tags=["Data Sources"])

_registry = SourceRegistryService()


@sources_router.get(
    "",
    response_model=tuple[DataSourceContract, ...],
    operation_id="data_sources_list",
)
def list_sources(session: DbSessionDep) -> tuple[DataSourceContract, ...]:
    """List all registered data sources."""
    return _registry.list_sources(session)


@sources_router.get(
    "/{source_id}",
    response_model=DataSourceContract,
    operation_id="data_sources_get",
)
def get_source(source_id: str, session: DbSessionDep) -> DataSourceContract:
    """Get one registered data source by ID."""
    return _registry.get_source(session, source_id)


@sources_admin_router.post(
    "/{source_id}/approve",
    response_model=DataSourceContract,
    operation_id="data_sources_approve",
)
def approve_source(
    source_id: str,
    body: SourceApprovalRequest,
    session: DbSessionDep,
    actor_user_id: ActorUserIdDep,
) -> DataSourceContract:
    """Approve a data source after checking its terms."""
    return _registry.approve(session, source_id, actor_user_id, body)


@sources_admin_router.post(
    "/{source_id}/revoke",
    response_model=DataSourceContract,
    operation_id="data_sources_revoke",
)
def revoke_source(source_id: str, session: DbSessionDep) -> DataSourceContract:
    """Revoke approval for a data source."""
    return _registry.revoke(session, source_id)
