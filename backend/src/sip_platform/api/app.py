"""FastAPI application factory wiring health checks and isolated domain routers."""

from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, FastAPI, Response, status
from pydantic import BaseModel, ConfigDict

from sip_platform import __version__
from sip_platform.core.config import Settings, get_settings
from sip_platform.core.layers import DOMAIN_REGISTRY, DataLayer
from sip_platform.core.readiness import DependencyState, ReadinessReport, evaluate_readiness
from sip_platform.domains.academy.router import router as academy_router
from sip_platform.domains.accounts_ops.router import router as accounts_ops_router
from sip_platform.domains.ai_research.router import router as ai_research_router
from sip_platform.domains.fundamentals.router import router as fundamentals_router
from sip_platform.domains.instruments.router import router as instruments_router
from sip_platform.domains.journal.router import router as journal_router
from sip_platform.domains.market_data.router import router as market_data_router
from sip_platform.domains.mutual_funds.router import router as mutual_funds_router
from sip_platform.domains.portfolio.router import router as portfolio_router
from sip_platform.domains.screener.router import router as screener_router
from sip_platform.domains.technicals.router import router as technicals_router
from sip_platform.domains.trading_lab.router import router as trading_lab_router

_DOMAIN_ROUTERS: tuple[APIRouter, ...] = (
    accounts_ops_router,
    instruments_router,
    market_data_router,
    fundamentals_router,
    screener_router,
    technicals_router,
    mutual_funds_router,
    portfolio_router,
    trading_lab_router,
    ai_research_router,
    academy_router,
    journal_router,
)


class HealthResponse(BaseModel):
    """Liveness response schema for local checks and container probes."""

    model_config = ConfigDict(frozen=True)

    status: str
    service: str
    version: str
    environment: str
    display_timezone: str
    domain_count: int


def create_app(
    settings: Settings | None = None,
    readiness_evaluator: Callable[[Settings], ReadinessReport] = evaluate_readiness,
) -> FastAPI:
    """Construct the modular monolith FastAPI application."""
    resolved = settings or get_settings()
    application = FastAPI(
        title=resolved.app_name,
        version=__version__,
        description=(
            "Modular monolith API for Indian equity and mutual-fund research (SIP-18 / B2)."
        ),
    )

    @application.get(
        "/health",
        response_model=HealthResponse,
        tags=["Platform"],
        operation_id="health_check",
    )
    def health_check() -> HealthResponse:
        return HealthResponse(
            status="ok",
            service=resolved.app_name,
            version=__version__,
            environment=resolved.environment,
            display_timezone=resolved.display_timezone,
            domain_count=len(DOMAIN_REGISTRY),
        )

    @application.get(
        "/health/ready",
        response_model=ReadinessReport,
        tags=["Platform"],
        operation_id="readiness_check",
    )
    def readiness_check(response: Response) -> ReadinessReport:
        report = readiness_evaluator(resolved)
        if report.status == DependencyState.UNAVAILABLE:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return report

    api_router = APIRouter(prefix=resolved.api_prefix)

    @api_router.get("/domains", tags=["Platform"], operation_id="list_domains")
    def list_domains() -> dict[str, Any]:
        return {
            "data_layers": [layer.value for layer in DataLayer],
            "domains": [asdict(descriptor) for descriptor in DOMAIN_REGISTRY],
        }

    for domain_router in _DOMAIN_ROUTERS:
        api_router.include_router(domain_router)

    application.include_router(api_router)
    return application


app = create_app()
