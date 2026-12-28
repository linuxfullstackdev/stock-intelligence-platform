"""Instrument Master FastAPI routers."""

from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from sip_platform.core.dependencies import DbSessionDep
from sip_platform.core.exceptions import NotFoundError
from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.instruments.contracts import (
    InstrumentContract,
    InstrumentHistory,
    InstrumentPage,
    SecurityType,
)
from sip_platform.domains.instruments.service import InstrumentMasterService

router = build_domain_status_router("instruments", InstrumentMasterService)

data_router = APIRouter(prefix="/instruments", tags=["Instrument Master"])

_service = InstrumentMasterService()


@data_router.get(
    "",
    response_model=InstrumentPage,
    operation_id="instruments_search",
)
def search_instruments(
    session: DbSessionDep,
    q: Annotated[str | None, Query(max_length=64)] = None,
    exchange: str | None = None,
    security_type: SecurityType | None = None,
    include_delisted: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InstrumentPage:
    """Search current instrument listings."""
    return _service.search(
        session,
        query=q,
        exchange=exchange,
        security_type=security_type,
        include_delisted=include_delisted,
        limit=limit,
        offset=offset,
    )


@data_router.get(
    "/resolve",
    response_model=InstrumentContract,
    operation_id="instruments_resolve",
)
def resolve_instrument(
    session: DbSessionDep,
    symbol: Annotated[str, Query(min_length=1, max_length=32)],
    exchange: str = "NSE",
    series: str | None = None,
    as_of: date | None = None,
) -> InstrumentContract:
    """Resolve an exchange/symbol (and optional series) to an instrument."""
    resolved = _service.resolve_by_symbol(
        session,
        exchange,
        symbol,
        series=series,
        as_of=as_of,
    )
    if resolved is None:
        code = f"{exchange.strip().upper()}:{symbol.strip().upper()}"
        raise NotFoundError(f"Instrument {code} not found.")
    return resolved


@data_router.get(
    "/{instrument_id}",
    response_model=InstrumentContract,
    operation_id="instruments_get",
)
def get_instrument(
    session: DbSessionDep,
    instrument_id: UUID,
) -> InstrumentContract:
    """Return the current identity of an instrument."""
    return _service.get_instrument(session, instrument_id)


@data_router.get(
    "/{instrument_id}/history",
    response_model=InstrumentHistory,
    operation_id="instruments_history",
)
def get_instrument_history(
    session: DbSessionDep,
    instrument_id: UUID,
) -> InstrumentHistory:
    """Return full ISIN, name, and listing history for an instrument."""
    return _service.get_history(session, instrument_id)
