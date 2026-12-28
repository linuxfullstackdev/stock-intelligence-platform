"""Instrument Master service for read-only identity resolution and history (SIP-21 / C1)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy import ColumnElement, and_, case, func, literal, null, or_, select, union_all
from sqlalchemy.orm import Session

from sip_platform.core.exceptions import ConflictError, NotFoundError
from sip_platform.domains._base import BaseDomainService
from sip_platform.domains.instruments.contracts import (
    InstrumentContract,
    InstrumentHistory,
    InstrumentPage,
    InstrumentSnapshot,
    IsinVersion,
    ListingStatus,
    ListingVersion,
    NameVersion,
    ReconciliationReport,
    SecurityType,
)
from sip_platform.domains.instruments.models import (
    InstrumentIsinModel,
    InstrumentListingModel,
    InstrumentModel,
    InstrumentNameModel,
)
from sip_platform.domains.instruments.reconciliation import reconcile_snapshot


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _valid_on(
    model: type[InstrumentIsinModel] | type[InstrumentNameModel] | type[InstrumentListingModel],
    as_of: date | None,
) -> ColumnElement[bool]:
    if as_of is None:
        return model.valid_to.is_(None)
    return and_(
        model.valid_from <= as_of,
        or_(model.valid_to.is_(None), model.valid_to > as_of),
    )


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _to_contract(
    instrument: InstrumentModel,
    listing: InstrumentListingModel,
    isin: str | None,
    name: str | None,
) -> InstrumentContract:
    status = ListingStatus(listing.status)
    return InstrumentContract(
        instrument_id=instrument.instrument_id,
        isin=isin,
        exchange=listing.exchange,
        symbol=listing.symbol,
        series=listing.series,
        name=name,
        security_type=SecurityType(instrument.security_type),
        status=status,
        is_active=status == ListingStatus.ACTIVE,
        is_synthetic=instrument.is_synthetic,
    )


class InstrumentMasterService(BaseDomainService):
    """Read-only service for stable instrument identity, resolution, search, and history."""

    domain_key = "instruments"
    implementation_status = "active"

    def resolve_by_symbol(
        self,
        session: Session,
        exchange: str,
        symbol: str,
        *,
        series: str | None = None,
        as_of: date | None = None,
    ) -> InstrumentContract | None:
        """Resolve an exchange/symbol to an instrument, optionally as-of a date."""
        clean_exchange = exchange.strip().upper()
        clean_symbol = symbol.strip().upper()
        clean_series = series.strip().upper() if series is not None else None

        stmt = (
            select(
                InstrumentModel,
                InstrumentListingModel,
                InstrumentIsinModel.isin,
                InstrumentNameModel.name,
            )
            .join(
                InstrumentListingModel,
                and_(
                    InstrumentListingModel.instrument_id == InstrumentModel.instrument_id,
                    _valid_on(InstrumentListingModel, as_of),
                ),
            )
            .outerjoin(
                InstrumentIsinModel,
                and_(
                    InstrumentIsinModel.instrument_id == InstrumentModel.instrument_id,
                    _valid_on(InstrumentIsinModel, as_of),
                ),
            )
            .outerjoin(
                InstrumentNameModel,
                and_(
                    InstrumentNameModel.instrument_id == InstrumentModel.instrument_id,
                    _valid_on(InstrumentNameModel, as_of),
                ),
            )
            .where(
                InstrumentListingModel.exchange == clean_exchange,
                InstrumentListingModel.symbol == clean_symbol,
                InstrumentListingModel.status != ListingStatus.DELISTED.value,
            )
        )
        if clean_series is not None:
            stmt = stmt.where(InstrumentListingModel.series == clean_series)

        stmt = stmt.order_by(
            case((InstrumentListingModel.series == "EQ", 0), else_=1),
            InstrumentListingModel.series.asc(),
        )

        rows = session.execute(stmt).all()
        if not rows:
            return None

        instrument_ids = {row[0].instrument_id for row in rows}
        if len(instrument_ids) > 1:
            raise ConflictError(
                f"Multiple instruments match {clean_exchange}:{clean_symbol}; specify a series."
            )

        instrument, listing, isin, name = rows[0]
        return _to_contract(instrument, listing, isin, name)

    def get_instrument(self, session: Session, instrument_id: UUID) -> InstrumentContract:
        """Return the current identity of an instrument, preferring ACTIVE, NSE, and EQ listings."""
        status_rank = case(
            (InstrumentListingModel.status == ListingStatus.ACTIVE.value, 0),
            (InstrumentListingModel.status == ListingStatus.SUSPENDED.value, 1),
            (InstrumentListingModel.status == ListingStatus.DELISTED.value, 2),
            else_=3,
        )
        exchange_rank = case((InstrumentListingModel.exchange == "NSE", 0), else_=1)
        series_rank = case((InstrumentListingModel.series == "EQ", 0), else_=1)

        stmt = (
            select(
                InstrumentModel,
                InstrumentListingModel,
                InstrumentIsinModel.isin,
                InstrumentNameModel.name,
            )
            .join(
                InstrumentListingModel,
                and_(
                    InstrumentListingModel.instrument_id == InstrumentModel.instrument_id,
                    InstrumentListingModel.valid_to.is_(None),
                ),
            )
            .outerjoin(
                InstrumentIsinModel,
                and_(
                    InstrumentIsinModel.instrument_id == InstrumentModel.instrument_id,
                    InstrumentIsinModel.valid_to.is_(None),
                ),
            )
            .outerjoin(
                InstrumentNameModel,
                and_(
                    InstrumentNameModel.instrument_id == InstrumentModel.instrument_id,
                    InstrumentNameModel.valid_to.is_(None),
                ),
            )
            .where(InstrumentModel.instrument_id == instrument_id)
            .order_by(
                status_rank,
                exchange_rank,
                series_rank,
                InstrumentListingModel.exchange.asc(),
                InstrumentListingModel.series.asc(),
            )
            .limit(1)
        )

        row = session.execute(stmt).first()
        if row is None:
            raise NotFoundError(f"Instrument {instrument_id} not found.")

        instrument, listing, isin, name = row
        return _to_contract(instrument, listing, isin, name)

    def get_history(self, session: Session, instrument_id: UUID) -> InstrumentHistory:
        """Return full ISIN, name, and listing history for an instrument, oldest first."""
        instrument = session.get(InstrumentModel, instrument_id)
        if instrument is None:
            raise NotFoundError(f"Instrument {instrument_id} not found.")

        isin_select = select(
            literal("isin").label("kind"),
            InstrumentIsinModel.valid_from.label("valid_from"),
            InstrumentIsinModel.valid_to.label("valid_to"),
            InstrumentIsinModel.source_id.label("source_id"),
            InstrumentIsinModel.source_timestamp_utc.label("source_timestamp_utc"),
            InstrumentIsinModel.ingested_at_utc.label("ingested_at_utc"),
            InstrumentIsinModel.isin.label("isin"),
            null().label("name"),
            null().label("exchange"),
            null().label("symbol"),
            null().label("series"),
            null().label("status"),
        ).where(InstrumentIsinModel.instrument_id == instrument_id)

        name_select = select(
            literal("name").label("kind"),
            InstrumentNameModel.valid_from.label("valid_from"),
            InstrumentNameModel.valid_to.label("valid_to"),
            InstrumentNameModel.source_id.label("source_id"),
            InstrumentNameModel.source_timestamp_utc.label("source_timestamp_utc"),
            InstrumentNameModel.ingested_at_utc.label("ingested_at_utc"),
            null().label("isin"),
            InstrumentNameModel.name.label("name"),
            null().label("exchange"),
            null().label("symbol"),
            null().label("series"),
            null().label("status"),
        ).where(InstrumentNameModel.instrument_id == instrument_id)

        listing_select = select(
            literal("listing").label("kind"),
            InstrumentListingModel.valid_from.label("valid_from"),
            InstrumentListingModel.valid_to.label("valid_to"),
            InstrumentListingModel.source_id.label("source_id"),
            InstrumentListingModel.source_timestamp_utc.label("source_timestamp_utc"),
            InstrumentListingModel.ingested_at_utc.label("ingested_at_utc"),
            null().label("isin"),
            null().label("name"),
            InstrumentListingModel.exchange.label("exchange"),
            InstrumentListingModel.symbol.label("symbol"),
            InstrumentListingModel.series.label("series"),
            InstrumentListingModel.status.label("status"),
        ).where(InstrumentListingModel.instrument_id == instrument_id)

        combined = union_all(isin_select, name_select, listing_select).subquery()
        rows = session.execute(
            select(combined).order_by(
                combined.c.valid_from.asc(),
                combined.c.exchange.asc(),
                combined.c.series.asc(),
            )
        ).all()

        isins: list[IsinVersion] = []
        names: list[NameVersion] = []
        listings: list[ListingVersion] = []
        for row in rows:
            if row.kind == "isin" and row.isin is not None:
                isins.append(
                    IsinVersion(
                        valid_from=row.valid_from,
                        valid_to=row.valid_to,
                        source_id=row.source_id,
                        source_timestamp=_as_utc(row.source_timestamp_utc),
                        ingestion_timestamp=_as_utc(row.ingested_at_utc),
                        isin=row.isin,
                    )
                )
            elif row.kind == "name" and row.name is not None:
                names.append(
                    NameVersion(
                        valid_from=row.valid_from,
                        valid_to=row.valid_to,
                        source_id=row.source_id,
                        source_timestamp=_as_utc(row.source_timestamp_utc),
                        ingestion_timestamp=_as_utc(row.ingested_at_utc),
                        name=row.name,
                    )
                )
            elif (
                row.kind == "listing"
                and row.exchange is not None
                and row.symbol is not None
                and row.series is not None
                and row.status is not None
            ):
                listings.append(
                    ListingVersion(
                        valid_from=row.valid_from,
                        valid_to=row.valid_to,
                        source_id=row.source_id,
                        source_timestamp=_as_utc(row.source_timestamp_utc),
                        ingestion_timestamp=_as_utc(row.ingested_at_utc),
                        exchange=row.exchange,
                        symbol=row.symbol,
                        series=row.series,
                        status=ListingStatus(row.status),
                    )
                )

        return InstrumentHistory(
            instrument_id=instrument.instrument_id,
            security_type=SecurityType(instrument.security_type),
            is_synthetic=instrument.is_synthetic,
            isins=tuple(isins),
            names=tuple(names),
            listings=tuple(listings),
        )

    def search(
        self,
        session: Session,
        *,
        query: str | None = None,
        exchange: str | None = None,
        security_type: SecurityType | None = None,
        include_delisted: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> InstrumentPage:
        """Search open listings with optional text, exchange, type, and delisted filters."""
        base_stmt = (
            select(
                InstrumentModel,
                InstrumentListingModel,
                InstrumentIsinModel.isin,
                InstrumentNameModel.name,
            )
            .join(
                InstrumentListingModel,
                and_(
                    InstrumentListingModel.instrument_id == InstrumentModel.instrument_id,
                    InstrumentListingModel.valid_to.is_(None),
                ),
            )
            .outerjoin(
                InstrumentIsinModel,
                and_(
                    InstrumentIsinModel.instrument_id == InstrumentModel.instrument_id,
                    InstrumentIsinModel.valid_to.is_(None),
                ),
            )
            .outerjoin(
                InstrumentNameModel,
                and_(
                    InstrumentNameModel.instrument_id == InstrumentModel.instrument_id,
                    InstrumentNameModel.valid_to.is_(None),
                ),
            )
        )

        if not include_delisted:
            base_stmt = base_stmt.where(
                InstrumentListingModel.status != ListingStatus.DELISTED.value
            )

        if exchange is not None:
            clean_exchange = exchange.strip().upper()
            if clean_exchange:
                base_stmt = base_stmt.where(InstrumentListingModel.exchange == clean_exchange)

        if security_type is not None:
            base_stmt = base_stmt.where(InstrumentModel.security_type == security_type.value)

        if query is not None:
            clean_query = query.strip()
            if clean_query:
                pattern = f"%{_escape_like(clean_query)}%"
                base_stmt = base_stmt.where(
                    or_(
                        InstrumentListingModel.symbol.ilike(pattern, escape="\\"),
                        InstrumentNameModel.name.ilike(pattern, escape="\\"),
                        InstrumentIsinModel.isin.ilike(pattern, escape="\\"),
                    )
                )

        count_stmt = select(func.count()).select_from(base_stmt.subquery())
        total = int(session.scalar(count_stmt) or 0)

        paged_stmt = (
            base_stmt.order_by(
                InstrumentListingModel.symbol.asc(),
                InstrumentListingModel.exchange.asc(),
                InstrumentListingModel.series.asc(),
                InstrumentModel.instrument_id.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
        rows = session.execute(paged_stmt).all()
        items = tuple(
            _to_contract(instrument, listing, isin, name)
            for instrument, listing, isin, name in rows
        )
        return InstrumentPage(items=items, total=total, limit=limit, offset=offset)

    def apply_snapshot(
        self, session: Session, snapshot: InstrumentSnapshot
    ) -> ReconciliationReport:
        """Reconcile a source's list into the master. The caller commits."""
        return reconcile_snapshot(session, snapshot)
