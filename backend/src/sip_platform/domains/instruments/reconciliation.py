"""Reconcile a source snapshot into the instrument master without changing stable IDs (C1).

Identity comes from the ISIN, or from exchange+symbol+series for indices, which have none.
Anything that would need a guess is reported as a conflict and left unapplied. The caller
owns the transaction: nothing is committed here.
"""

from collections import Counter
from datetime import UTC, date
from enum import StrEnum, auto
from hashlib import sha256
from typing import NamedTuple
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sip_platform.domains.instruments.contracts import (
    ConflictReason,
    InstrumentContract,
    InstrumentSnapshot,
    InstrumentSnapshotRow,
    ListingStatus,
    ReconciliationConflict,
    ReconciliationReport,
    SecurityType,
)
from sip_platform.domains.instruments.models import (
    InstrumentIsinModel,
    InstrumentListingModel,
    InstrumentModel,
    InstrumentNameModel,
    InstrumentSnapshotModel,
)
from sip_platform.shared_finance.provenance import FreshnessTier, ProvenanceStamp

# Arbitrary fixed key: PostgreSQL runs one reconciliation at a time.
_RECONCILE_LOCK_KEY = 2_100_001


class _Result(StrEnum):
    CREATED = auto()
    UPDATED = auto()
    UNCHANGED = auto()


class _Conflict(NamedTuple):
    reason: ConflictReason
    instrument_id: UUID | None = None


class _VersionFields(NamedTuple):
    valid_from: date
    provenance: ProvenanceStamp

    def as_kwargs(self) -> dict[str, object]:
        return {
            "valid_from": self.valid_from,
            "source_id": self.provenance.source_id,
            "source_timestamp_utc": self.provenance.source_timestamp.astimezone(UTC),
            "ingested_at_utc": self.provenance.ingestion_timestamp.astimezone(UTC),
        }


_SYMBOL_HELD_REASONS = (ConflictReason.SYMBOL_IN_USE, ConflictReason.ISIN_CHANGED)


def reconcile_snapshot(session: Session, snapshot: InstrumentSnapshot) -> ReconciliationReport:
    """Apply a snapshot, versioning changes and reporting conflicts and missing listings."""
    if session.get_bind().dialect.name == "postgresql":
        session.execute(select(func.pg_advisory_xact_lock(_RECONCILE_LOCK_KEY)))

    # Names span exchanges, so a snapshot older than any applied one can rewrite newer facts.
    latest = session.scalar(select(func.max(InstrumentSnapshotModel.as_of)))
    if latest is not None and snapshot.as_of < latest:
        return ReconciliationReport(
            created=0,
            updated=0,
            unchanged=0,
            conflicts=tuple(
                _to_conflict(row, _Conflict(ConflictReason.STALE_SNAPSHOT)) for row in snapshot.rows
            ),
            missing=(),
        )

    conflicts = _preflight_conflicts(snapshot.rows)
    # A fixed order (delistings first) makes the result independent of the source's row order.
    pending = sorted(
        (index for index in range(len(snapshot.rows)) if index not in conflicts),
        key=lambda index: _apply_order(snapshot.rows[index]),
    )
    results: Counter[_Result] = Counter()

    # A symbol may be freed by a later row, so retry blocked rows until nothing moves.
    while pending:
        blocked: dict[int, _Conflict] = {}
        for index in pending:
            outcome = _apply_row(session, snapshot, snapshot.rows[index])
            if isinstance(outcome, _Result):
                results[outcome] += 1
            elif outcome.reason in _SYMBOL_HELD_REASONS:
                blocked[index] = outcome
            else:
                conflicts[index] = outcome
        if len(blocked) == len(pending):
            conflicts.update(blocked)
            break
        pending = list(blocked)

    report = ReconciliationReport(
        created=results[_Result.CREATED],
        updated=results[_Result.UPDATED],
        unchanged=results[_Result.UNCHANGED],
        conflicts=tuple(
            _to_conflict(snapshot.rows[index], conflicts[index]) for index in sorted(conflicts)
        ),
        missing=_find_missing(session, snapshot),
    )
    # A fully rejected snapshot must not make later valid ones look stale.
    if results and not _is_replay(session, snapshot, report):
        _record_run(session, snapshot, report)
    return report


def _content_hash(snapshot: InstrumentSnapshot) -> str:
    """Fingerprint the rows, ignoring their order, to tell a replay from a corrected file."""
    rows = sorted(row.model_dump_json() for row in snapshot.rows)
    return sha256("\n".join(rows).encode()).hexdigest()


def _is_replay(
    session: Session, snapshot: InstrumentSnapshot, report: ReconciliationReport
) -> bool:
    """Tell whether this run repeats a recorded one, so replays add no evidence."""
    if report.created or report.updated:
        return False
    recorded = select(InstrumentSnapshotModel.snapshot_id).where(
        InstrumentSnapshotModel.exchange == snapshot.exchange,
        InstrumentSnapshotModel.as_of == snapshot.as_of,
        InstrumentSnapshotModel.is_synthetic == _is_synthetic(snapshot),
        InstrumentSnapshotModel.source_id == snapshot.provenance.source_id,
        InstrumentSnapshotModel.source_timestamp_utc
        == snapshot.provenance.source_timestamp.astimezone(UTC),
        InstrumentSnapshotModel.content_sha256 == _content_hash(snapshot),
    )
    return session.scalar(recorded.limit(1)) is not None


def _record_run(
    session: Session, snapshot: InstrumentSnapshot, report: ReconciliationReport
) -> None:
    session.add(
        InstrumentSnapshotModel(
            exchange=snapshot.exchange,
            as_of=snapshot.as_of,
            is_synthetic=_is_synthetic(snapshot),
            source_id=snapshot.provenance.source_id,
            source_timestamp_utc=snapshot.provenance.source_timestamp.astimezone(UTC),
            ingested_at_utc=snapshot.provenance.ingestion_timestamp.astimezone(UTC),
            content_sha256=_content_hash(snapshot),
            created=report.created,
            updated=report.updated,
            unchanged=report.unchanged,
            conflicts=len(report.conflicts),
            missing=len(report.missing),
        )
    )
    session.flush()


def _apply_order(row: InstrumentSnapshotRow) -> tuple[bool, str, str, str]:
    return (row.status is not ListingStatus.DELISTED, row.symbol, row.series, row.isin or "")


def _preflight_conflicts(rows: tuple[InstrumentSnapshotRow, ...]) -> dict[int, _Conflict]:
    """Find rows that contradict each other, keyed by row position."""
    # Two rows contradict each other when both hold the symbol, or when neither has an ISIN to
    # tell them apart. A delisted row and its symbol's new holder may appear together.
    holders = Counter(
        (row.symbol, row.series) for row in rows if row.status is not ListingStatus.DELISTED
    )
    without_isin = Counter((row.symbol, row.series) for row in rows if row.isin is None)
    by_isin = Counter((row.isin, row.series) for row in rows if row.isin)
    shared: dict[str, set[tuple[str, SecurityType]]] = {}
    for row in rows:
        if row.isin:
            shared.setdefault(row.isin, set()).add((row.name, row.security_type))

    conflicts: dict[int, _Conflict] = {}
    for index, row in enumerate(rows):
        symbol = (row.symbol, row.series)
        if (
            (row.status is not ListingStatus.DELISTED and holders[symbol] > 1)
            or (row.isin is None and without_isin[symbol] > 1)
            or (row.isin and by_isin[(row.isin, row.series)] > 1)
        ):
            conflicts[index] = _Conflict(ConflictReason.DUPLICATE_ROW)
        elif row.isin and len(shared[row.isin]) > 1:
            conflicts[index] = _Conflict(ConflictReason.INCONSISTENT_ROWS)
    return conflicts


def _to_conflict(row: InstrumentSnapshotRow, conflict: _Conflict) -> ReconciliationConflict:
    return ReconciliationConflict(
        symbol=row.symbol,
        series=row.series,
        isin=row.isin,
        reason=conflict.reason,
        instrument_id=conflict.instrument_id,
    )


def _is_synthetic(snapshot: InstrumentSnapshot) -> bool:
    return snapshot.provenance.freshness_tier is FreshnessTier.SYNTHETIC


def _apply_row(
    session: Session, snapshot: InstrumentSnapshot, row: InstrumentSnapshotRow
) -> _Result | _Conflict:
    """Decide the whole row first, then write, so a conflict never leaves a partial change."""
    if row.isin is None and row.security_type is not SecurityType.INDEX:
        return _Conflict(ConflictReason.MISSING_ISIN)
    if row.isin is not None and row.security_type is SecurityType.INDEX:
        return _Conflict(ConflictReason.UNEXPECTED_ISIN)

    instrument_id = _match_instrument(session, snapshot.exchange, row)
    if isinstance(instrument_id, _Conflict):
        return instrument_id

    version = _VersionFields(snapshot.as_of, snapshot.provenance)
    if instrument_id is None:
        _create(session, snapshot, row, version)
        return _Result.CREATED

    instrument = session.get_one(InstrumentModel, instrument_id)
    if instrument.security_type != row.security_type.value:
        return _Conflict(ConflictReason.SECURITY_TYPE_CHANGED, instrument_id)
    if instrument.is_synthetic != _is_synthetic(snapshot):
        return _Conflict(ConflictReason.SYNTHETIC_MIX, instrument_id)

    name = session.scalars(
        select(InstrumentNameModel).where(
            InstrumentNameModel.instrument_id == instrument_id,
            InstrumentNameModel.valid_to.is_(None),
        )
    ).one()
    listing = session.scalar(
        select(InstrumentListingModel).where(
            InstrumentListingModel.instrument_id == instrument_id,
            InstrumentListingModel.exchange == snapshot.exchange,
            InstrumentListingModel.series == row.series,
            InstrumentListingModel.valid_to.is_(None),
        )
    )
    if (
        listing is not None
        and row.status is ListingStatus.DELISTED
        and listing.status != ListingStatus.DELISTED.value
        and listing.symbol != row.symbol
    ) or (
        listing is None
        and row.status is ListingStatus.DELISTED
        and _symbol_holder(session, snapshot.exchange, row) is not None
    ):
        # The row may describe an old symbol, so it must not delist the current one, nor add a
        # listing on a symbol that another instrument holds.
        return _Conflict(ConflictReason.DELISTED_SYMBOL_MISMATCH, instrument_id)
    name_changed = name.name != row.name
    listing_changed = listing is None or (listing.symbol, listing.status) != (
        row.symbol,
        row.status.value,
    )
    if not name_changed and not listing_changed:
        return _Result.UNCHANGED
    if (name_changed and name.valid_from >= snapshot.as_of) or (
        listing is not None and listing_changed and listing.valid_from >= snapshot.as_of
    ):
        return _Conflict(ConflictReason.STALE_SNAPSHOT, instrument_id)

    # Close old versions before inserting: the partial unique indexes allow one open row.
    if name_changed:
        name.valid_to = snapshot.as_of
    if listing is not None and listing_changed:
        listing.valid_to = snapshot.as_of
    session.flush()
    if name_changed:
        session.add(
            InstrumentNameModel(instrument_id=instrument_id, name=row.name, **version.as_kwargs())
        )
    if listing_changed:
        session.add(_new_listing(instrument_id, snapshot.exchange, row, version))
    session.flush()
    return _Result.UPDATED


def _symbol_holder(session: Session, exchange: str, row: InstrumentSnapshotRow) -> UUID | None:
    return session.scalar(
        select(InstrumentListingModel.instrument_id).where(
            InstrumentListingModel.exchange == exchange,
            InstrumentListingModel.symbol == row.symbol,
            InstrumentListingModel.series == row.series,
            InstrumentListingModel.status != ListingStatus.DELISTED.value,
            InstrumentListingModel.valid_to.is_(None),
        )
    )


def _match_instrument(
    session: Session, exchange: str, row: InstrumentSnapshotRow
) -> UUID | _Conflict | None:
    symbol_holder = _symbol_holder(session, exchange, row)
    if row.isin is None:
        known_index = _find_index(session, exchange, row)
        if known_index is not None:
            if known_index == symbol_holder or row.status is ListingStatus.DELISTED:
                return known_index
            # Without an ISIN, a revived index and a new one look the same. Never guess.
            return _Conflict(ConflictReason.SYMBOL_REUSED, known_index)
        if symbol_holder is not None:
            return _Conflict(ConflictReason.SYMBOL_IN_USE, symbol_holder)
        return None

    isin_holder = session.scalar(
        select(InstrumentIsinModel.instrument_id).where(
            InstrumentIsinModel.isin == row.isin, InstrumentIsinModel.valid_to.is_(None)
        )
    )
    if symbol_holder is None or symbol_holder == isin_holder:
        return isin_holder
    if row.status is ListingStatus.DELISTED and isin_holder is not None:
        return isin_holder  # A delisted row does not claim the symbol.
    if isin_holder is None:
        # New ISIN on a known symbol: a corporate action or symbol reuse. Never guess.
        return _Conflict(ConflictReason.ISIN_CHANGED, symbol_holder)
    return _Conflict(ConflictReason.SYMBOL_IN_USE, isin_holder)


def _find_index(session: Session, exchange: str, row: InstrumentSnapshotRow) -> UUID | None:
    """Find the latest index with this symbol, active or discontinued."""
    return session.scalar(
        select(InstrumentListingModel.instrument_id)
        .join(
            InstrumentModel, InstrumentModel.instrument_id == InstrumentListingModel.instrument_id
        )
        .where(
            InstrumentListingModel.exchange == exchange,
            InstrumentListingModel.symbol == row.symbol,
            InstrumentListingModel.series == row.series,
            InstrumentListingModel.valid_to.is_(None),
            InstrumentModel.security_type == SecurityType.INDEX.value,
        )
        .order_by(InstrumentListingModel.valid_from.desc())
        .limit(1)
    )


def _create(
    session: Session,
    snapshot: InstrumentSnapshot,
    row: InstrumentSnapshotRow,
    version: _VersionFields,
) -> None:
    instrument = InstrumentModel(
        security_type=row.security_type.value, is_synthetic=_is_synthetic(snapshot)
    )
    session.add(instrument)
    session.flush()
    instrument_id = instrument.instrument_id
    if row.isin is not None:
        session.add(
            InstrumentIsinModel(instrument_id=instrument_id, isin=row.isin, **version.as_kwargs())
        )
    session.add(
        InstrumentNameModel(instrument_id=instrument_id, name=row.name, **version.as_kwargs())
    )
    session.add(_new_listing(instrument_id, snapshot.exchange, row, version))
    session.flush()


def _new_listing(
    instrument_id: UUID, exchange: str, row: InstrumentSnapshotRow, version: _VersionFields
) -> InstrumentListingModel:
    return InstrumentListingModel(
        instrument_id=instrument_id,
        exchange=exchange,
        symbol=row.symbol,
        series=row.series,
        status=row.status.value,
        **version.as_kwargs(),
    )


def _find_missing(session: Session, snapshot: InstrumentSnapshot) -> tuple[InstrumentContract, ...]:
    """List open listings the snapshot omits. Absence is reported, never treated as delisting."""
    symbols = {(row.symbol, row.series) for row in snapshot.rows}
    isins = {(row.isin, row.series) for row in snapshot.rows if row.isin}
    records = session.execute(
        select(
            InstrumentListingModel,
            InstrumentModel,
            InstrumentIsinModel.isin,
            InstrumentNameModel.name,
        )
        .join(
            InstrumentModel, InstrumentModel.instrument_id == InstrumentListingModel.instrument_id
        )
        .outerjoin(
            InstrumentIsinModel,
            (InstrumentIsinModel.instrument_id == InstrumentModel.instrument_id)
            & InstrumentIsinModel.valid_to.is_(None),
        )
        .outerjoin(
            InstrumentNameModel,
            (InstrumentNameModel.instrument_id == InstrumentModel.instrument_id)
            & InstrumentNameModel.valid_to.is_(None),
        )
        .where(
            InstrumentListingModel.exchange == snapshot.exchange,
            InstrumentListingModel.status != ListingStatus.DELISTED.value,
            InstrumentListingModel.valid_to.is_(None),
            InstrumentListingModel.valid_from <= snapshot.as_of,
            InstrumentModel.is_synthetic == _is_synthetic(snapshot),
        )
        .order_by(InstrumentListingModel.symbol, InstrumentListingModel.series)
    ).all()
    return tuple(
        InstrumentContract(
            instrument_id=instrument.instrument_id,
            isin=isin,
            exchange=listing.exchange,
            symbol=listing.symbol,
            series=listing.series,
            name=name,
            security_type=SecurityType(instrument.security_type),
            status=ListingStatus(listing.status),
            is_active=listing.status == ListingStatus.ACTIVE.value,
            is_synthetic=instrument.is_synthetic,
        )
        for listing, instrument, isin, name in records
        if (listing.symbol, listing.series) not in symbols and (isin, listing.series) not in isins
    )
