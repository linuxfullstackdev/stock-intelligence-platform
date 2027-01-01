"""FastAPI application factory wiring health checks, exception handlers, and domain routers."""

from collections.abc import Callable
from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session, sessionmaker

from sip_platform import __version__
from sip_platform.core.config import Settings, get_settings
from sip_platform.core.database import create_session_factory
from sip_platform.core.dependencies import DbSessionDep
from sip_platform.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    RateLimitedError,
    ValidationError,
)
from sip_platform.core.layers import DOMAIN_REGISTRY, DataLayer
from sip_platform.core.rate_limit import RateLimiter
from sip_platform.core.readiness import DependencyState, ReadinessReport, evaluate_readiness
from sip_platform.domains.academy.router import router as academy_router
from sip_platform.domains.accounts_ops.contracts import UserPrincipalContract, UserRole
from sip_platform.domains.accounts_ops.dependencies import (
    get_current_principal,
    require_roles,
)
from sip_platform.domains.accounts_ops.router import router as accounts_ops_router
from sip_platform.domains.ai_research.router import router as ai_research_router
from sip_platform.domains.fundamentals.router import router as fundamentals_router
from sip_platform.domains.instruments.router import data_router as instruments_data_router
from sip_platform.domains.instruments.router import router as instruments_router
from sip_platform.domains.journal.router import router as journal_router
from sip_platform.domains.market_data.errors import SourceNotApprovedError
from sip_platform.domains.market_data.router import (
    actions_admin_router,
    latest_admin_router,
    quality_admin_router,
    runs_admin_router,
    sources_admin_router,
    sources_router,
)
from sip_platform.domains.market_data.router import router as market_data_router
from sip_platform.domains.market_data.security_list import require_instrument_viewer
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


def _register_domain_exception_handlers(application: FastAPI) -> None:
    @application.exception_handler(AuthenticationError)
    def _handle_auth_error(_request: Request, exc: AuthenticationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"error": exc.code, "detail": exc.message},
            headers={"WWW-Authenticate": "Bearer"},
        )

    @application.exception_handler(AuthorizationError)
    def _handle_authz_error(_request: Request, exc: AuthorizationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"error": exc.code, "detail": exc.message},
        )

    @application.exception_handler(RateLimitedError)
    def _handle_rate_limited(_request: Request, exc: RateLimitedError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"error": exc.code, "detail": exc.message},
            headers={"Retry-After": str(exc.retry_after_seconds)},
        )

    @application.exception_handler(ConflictError)
    def _handle_conflict(_request: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": exc.code, "detail": exc.message},
        )

    @application.exception_handler(NotFoundError)
    def _handle_not_found(_request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": exc.code, "detail": exc.message},
        )

    @application.exception_handler(ValidationError)
    def _handle_validation_error(_request: Request, exc: ValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"error": exc.code, "detail": exc.message},
        )

    @application.exception_handler(SourceNotApprovedError)
    def _handle_source_not_approved(_request: Request, exc: SourceNotApprovedError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": exc.code, "detail": exc.message},
        )


def create_app(
    settings: Settings | None = None,
    readiness_evaluator: Callable[[Settings], ReadinessReport] = evaluate_readiness,
    session_factory: sessionmaker[Session] | None = None,
) -> FastAPI:
    """Construct the modular monolith FastAPI application."""
    resolved = settings or get_settings()
    resolved_factory = session_factory or (
        create_session_factory(resolved.database_url) if resolved.database_url else None
    )

    application = FastAPI(
        title=resolved.app_name,
        version=__version__,
        description=(
            "Modular monolith API for Indian equity and mutual-fund research (SIP-20 / B4)."
        ),
    )
    application.state.settings = resolved
    application.state.session_factory = resolved_factory
    application.state.rate_limiter = RateLimiter(resolved.redis_url)
    _register_domain_exception_handlers(application)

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

    def _require_admin_actor(
        request: Request,
        principal: Annotated[UserPrincipalContract, Depends(require_roles(UserRole.ADMIN))],
    ) -> None:
        request.state.actor_user_id = principal.user_id

    def _require_instrument_viewer(
        principal: Annotated[UserPrincipalContract, Depends(get_current_principal)],
        session: DbSessionDep,
    ) -> None:
        require_instrument_viewer(session, principal.user_id)

    api_router.include_router(
        instruments_data_router,
        dependencies=[Depends(_require_instrument_viewer)],
    )
    api_router.include_router(
        sources_router,
        dependencies=[Depends(get_current_principal)],
    )
    api_router.include_router(
        sources_admin_router,
        dependencies=[Depends(_require_admin_actor)],
    )
    api_router.include_router(
        actions_admin_router,
        dependencies=[Depends(_require_admin_actor)],
    )
    api_router.include_router(
        latest_admin_router,
        dependencies=[Depends(_require_admin_actor)],
    )
    api_router.include_router(
        quality_admin_router,
        dependencies=[Depends(_require_admin_actor)],
    )
    api_router.include_router(
        runs_admin_router,
        dependencies=[Depends(_require_admin_actor)],
    )

    application.include_router(api_router)
    return application


app = create_app()
