"""Market Data FastAPI routers."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from sip_platform.core.dependencies import ActorUserIdDep, DbSessionDep
from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.market_data.contracts import (
    DataSourceContract,
    IngestionRunPage,
    LatestPriceContract,
    LatestPriceRunContract,
    QualityIssueKind,
    QualityIssuePage,
    QualityReportContract,
    RunStatus,
    SecurityListRunContract,
    SourceApprovalRequest,
)
from sip_platform.domains.market_data.jobs import list_runs
from sip_platform.domains.market_data.latest_prices import list_refreshes, read_latest
from sip_platform.domains.market_data.quality import latest_report, list_issues
from sip_platform.domains.market_data.registry import SourceRegistryService
from sip_platform.domains.market_data.security_list import list_loads
from sip_platform.domains.market_data.service import MarketDataService

router = build_domain_status_router("market_data", MarketDataService)

sources_router = APIRouter(prefix="/market_data/sources", tags=["Data Sources"])
sources_admin_router = APIRouter(prefix="/market_data/sources", tags=["Data Sources"])

runs_admin_router = APIRouter(prefix="/market_data/ingestion-runs", tags=["Data Sources"])

quality_admin_router = APIRouter(prefix="/market_data/data-quality", tags=["Data Sources"])

latest_admin_router = APIRouter(prefix="/market_data/latest-prices", tags=["Prices"])

_registry = SourceRegistryService()


@latest_admin_router.get(
    "",
    response_model=tuple[LatestPriceContract, ...],
    operation_id="market_data_latest_prices",
)
def get_latest_prices(
    session: DbSessionDep,
    actor_user_id: ActorUserIdDep,
    instrument_id: Annotated[list[UUID], Query(min_length=1, max_length=100)],
) -> tuple[LatestPriceContract, ...]:
    """Newest prices for up to 100 securities, for the source's approver only."""
    return read_latest(
        session, instrument_id, viewer_user_id=actor_user_id, current=datetime.now(tz=UTC)
    )


@latest_admin_router.get(
    "/refreshes",
    response_model=tuple[LatestPriceRunContract, ...],
    operation_id="market_data_latest_price_refreshes",
)
def get_latest_price_refreshes(
    session: DbSessionDep,
    actor_user_id: ActorUserIdDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> tuple[LatestPriceRunContract, ...]:
    """List refreshes and their errors. It returns counts, never prices."""
    return list_refreshes(session, viewer_user_id=actor_user_id, limit=limit)


@quality_admin_router.get(
    "/{source_id}", response_model=QualityReportContract, operation_id="market_data_quality_report"
)
def get_quality_report(
    source_id: str, session: DbSessionDep, actor_user_id: ActorUserIdDep
) -> QualityReportContract:
    """Totals of the feed's newest data-quality check."""
    return latest_report(session, source_id, viewer_user_id=actor_user_id)


@quality_admin_router.get(
    "/{source_id}/issues",
    response_model=QualityIssuePage,
    operation_id="market_data_quality_issues",
)
def get_quality_issues(
    source_id: str,
    session: DbSessionDep,
    actor_user_id: ActorUserIdDep,
    kind: QualityIssueKind | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> QualityIssuePage:
    """Securities with findings in the newest check, and the dates. It returns no prices."""
    return list_issues(
        session, source_id, viewer_user_id=actor_user_id, kind=kind, limit=limit, offset=offset
    )


@runs_admin_router.get(
    "", response_model=IngestionRunPage, operation_id="market_data_ingestion_runs"
)
def get_ingestion_runs(
    session: DbSessionDep,
    status: RunStatus | None = None,
    source_id: Annotated[str | None, Query(max_length=64)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> IngestionRunPage:
    """List price downloads and their errors. It returns counts, never prices."""
    return list_runs(session, status=status, source_id=source_id, limit=limit, offset=offset)


@runs_admin_router.get(
    "/security-list",
    response_model=tuple[SecurityListRunContract, ...],
    operation_id="market_data_security_list_runs",
)
def get_security_list_runs(
    session: DbSessionDep,
    actor_user_id: ActorUserIdDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> tuple[SecurityListRunContract, ...]:
    """List loads of the security list with their conflicts, for the source's approver."""
    return list_loads(session, viewer_user_id=actor_user_id, limit=limit)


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
