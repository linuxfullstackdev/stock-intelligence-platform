"""Read stored prices. Every read checks who may see the source (C3, ADR-004)."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sip_platform.core.exceptions import AuthorizationError
from sip_platform.domains.market_data.contracts import BarQuery, MarketBarContract, PermittedUse
from sip_platform.domains.market_data.models import (
    DataSourceModel,
    PriceBarEodModel,
    PriceBarIntraday15mModel,
)
from sip_platform.domains.market_data.registry import SourceRegistryService
from sip_platform.shared_finance.provenance import FreshnessTier, ProvenanceStamp
from sip_platform.shared_finance.timezones import IST_ZONE, ensure_utc

_registry = SourceRegistryService()


def require_viewer(session: Session, source_id: str, viewer_user_id: UUID) -> None:
    """Allow the read only for an approved source whose licence covers this user.

    A PERSONAL_ONLY source belongs to the admin who accepted its terms, and to nobody else.
    """
    source = _registry.require_approved(session, source_id)
    if source.permitted_use in (PermittedUse.SYNTHETIC_DEV, PermittedUse.COMMERCIAL):
        return
    owner = session.scalar(
        select(DataSourceModel.approved_by_user_id).where(DataSourceModel.source_id == source_id)
    )
    if source.permitted_use is not PermittedUse.PERSONAL_ONLY or owner != viewer_user_id:
        raise AuthorizationError("This source's licence does not allow showing you its data.")


def read_bars(
    session: Session, query: BarQuery, *, source_id: str, viewer_user_id: UUID
) -> tuple[MarketBarContract, ...]:
    """Return the newest revision of each bar from one source, oldest bar first."""
    require_viewer(session, source_id, viewer_user_id)
    model: type[PriceBarEodModel] | type[PriceBarIntraday15mModel]
    key: Any
    first: date | datetime
    end: date | datetime
    if query.timeframe == "1d":
        model, key = PriceBarEodModel, PriceBarEodModel.trade_date_ist
        first, end = query.from_date, query.to_date + timedelta(days=1)
    else:
        model, key = PriceBarIntraday15mModel, PriceBarIntraday15mModel.bar_start_utc
        first, end = _ist_midnight(query.from_date), _ist_midnight(query.to_date, days_later=1)

    in_range = (
        model.instrument_id == query.instrument_id,
        model.source_id == source_id,
        key >= first,
        key < end,
    )
    newest = (
        select(key.label("stamp"), func.max(model.revision).label("revision"))
        .where(*in_range)
        .group_by(key)
        .subquery()
    )
    rows = session.execute(
        select(model, key)
        .join(newest, (key == newest.c.stamp) & (model.revision == newest.c.revision))
        .where(*in_range)
        .order_by(key)
    )
    return tuple(_to_contract(row, stamp, query.timeframe) for row, stamp in rows)


def _ist_midnight(day: date, *, days_later: int = 0) -> datetime:
    return datetime.combine(day + timedelta(days=days_later), time(0), IST_ZONE).astimezone(UTC)


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else ensure_utc(value)


def _to_contract(
    row: PriceBarEodModel | PriceBarIntraday15mModel, stamp: date | datetime, timeframe: str
) -> MarketBarContract:
    return MarketBarContract(
        instrument_id=row.instrument_id,
        bar_timestamp=_utc(stamp) if isinstance(stamp, datetime) else _ist_midnight(stamp),
        timeframe=timeframe,
        open=row.open,
        high=row.high,
        low=row.low,
        close=row.close,
        volume=row.volume,
        provenance=ProvenanceStamp(
            source_id=row.source_id,
            freshness_tier=FreshnessTier(row.freshness_tier),
            source_timestamp=_utc(row.source_timestamp_utc),
            ingestion_timestamp=_utc(row.ingested_at_utc),
            adjustment_basis=row.adjustment_basis,
        ),
    )
