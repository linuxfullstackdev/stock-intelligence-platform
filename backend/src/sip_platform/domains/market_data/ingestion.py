"""Idempotent price ingestion: fetch, keep the raw response, then append normalized bars (C3).

Raw responses are committed before parsing, so unusable data can still be inspected. Bars are
never updated: a changed value is appended as a new revision and an identical one adds nothing.
"""

import logging
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session, sessionmaker

from sip_platform.core.exceptions import DomainError, ValidationError
from sip_platform.domains.instruments.contracts import InstrumentMasterPort
from sip_platform.domains.market_data.adapters.base import ProviderAdapter, RawResponse
from sip_platform.domains.market_data.adjustments import is_rewritten
from sip_platform.domains.market_data.contracts import (
    BarRequest,
    IngestionRunContract,
    MarketBarContract,
    RunStatus,
)
from sip_platform.domains.market_data.history import (
    FEEDS,
    as_utc,
    covered_until,
    ist_midnight,
    lock,
    lock_scale,
    newest_refresh,
    request_refresh,
)
from sip_platform.domains.market_data.models import (
    IngestionRunModel,
    PriceBarEodModel,
    PriceBarIntraday15mModel,
    RawPayloadModel,
)
from sip_platform.domains.market_data.registry import SourceRegistryService
from sip_platform.domains.market_data.scale import load_events
from sip_platform.shared_finance.provenance import FreshnessTier
from sip_platform.shared_finance.timezones import to_ist

_log = logging.getLogger(__name__)
_registry = SourceRegistryService()
# Recent days are fetched again each time, to pick up late data and corrections.
OVERLAP_DAYS = 7
_Counts = tuple[int, int, int]


def _utc_now() -> datetime:
    return datetime.now(tz=UTC)


def next_range(
    session: Session,
    source_id: str,
    instrument_id: UUID,
    timeframe: str,
    *,
    today_ist: date,
    backfill_days: int,
) -> tuple[date, date] | None:
    """Return the dates still to fetch up to yesterday, or None when already up to date.

    Only an unbroken stretch of successful runs from the first wanted day counts as done, so
    gaps and requests for a longer history are filled. After a full download was asked for, only
    runs started later count.
    """
    yesterday = today_ist - timedelta(days=1)
    start = today_ist - timedelta(days=backfill_days)
    done = covered_until(session, source_id, instrument_id, timeframe, start=start)
    if done >= yesterday:
        return None
    return max(start, done - timedelta(days=OVERLAP_DAYS - 1)), yesterday


def ingest_prices(
    session_factory: sessionmaker[Session],
    adapter: ProviderAdapter,
    instruments: InstrumentMasterPort,
    request: BarRequest,
    *,
    now: Callable[[], datetime] = _utc_now,
    out_of_time: Callable[[], bool] = lambda: False,
) -> IngestionRunContract:
    """Run one ingestion and record its outcome. Expected failures are returned, not raised.

    When `out_of_time`, stop after the current response and record only the dates covered.
    """
    source = adapter.source_metadata()
    if source.retention_ttl_days is not None:
        raise ValidationError("This source limits retention, and deleting on time is not built.")
    with session_factory() as session:
        instrument = instruments.get_instrument(session, request.instrument_id)
        if instrument.isin != request.isin:
            raise ValidationError("The requested ISIN is not the instrument's current ISIN.")
        if instrument.is_synthetic != (source.freshness_tier is FreshnessTier.SYNTHETIC):
            raise ValidationError("Synthetic and real data cannot be mixed.")
        run_id = _start_run(session, source.source_id, request, now())

    totals: _Counts = (0, 0, 0)
    covered = request.to_date
    try:
        for raw in adapter.download(request):
            with session_factory() as session:
                payload_id = _store_raw(session, source.source_id, run_id, raw)
                session.commit()
            bars = adapter.parse(raw, request)
            with session_factory() as session:
                counts = _store_bars(
                    session, request, raw, bars, payload_id, now(), source.source_id
                )
                _registry.hold_approval(session, source.source_id)
                session.commit()
            totals = (totals[0] + counts[0], totals[1] + counts[1], totals[2] + counts[2])
            if out_of_time():
                covered = raw.to_date
                break
    except DomainError as exc:
        _log.warning("Ingestion run %s failed: %s", run_id, exc.code)
        return _finish_run(session_factory, run_id, totals, now(), (exc.code, exc.message))
    except Exception as exc:
        # The message could hold request details, so only the type is stored.
        _finish_run(
            session_factory, run_id, totals, now(), ("unexpected_error", type(exc).__name__)
        )
        raise
    return _finish_run(session_factory, run_id, totals, now(), None, covered)


def _start_run(session: Session, source_id: str, request: BarRequest, started: datetime) -> UUID:
    """Open a run. One left RUNNING for the same series was interrupted, so close it."""
    session.execute(
        update(IngestionRunModel)
        .where(
            IngestionRunModel.source_id == source_id,
            IngestionRunModel.instrument_id == request.instrument_id,
            IngestionRunModel.timeframe == request.timeframe,
            IngestionRunModel.status == RunStatus.RUNNING.value,
        )
        .values(status=RunStatus.FAILED.value, error_code="interrupted", finished_at_utc=started)
    )
    run_id = uuid4()
    session.add(
        IngestionRunModel(
            run_id=run_id,
            source_id=source_id,
            instrument_id=request.instrument_id,
            timeframe=request.timeframe,
            from_date=request.from_date,
            to_date=request.to_date,
            status=RunStatus.RUNNING.value,
            started_at_utc=started,
        )
    )
    session.commit()
    return run_id


def _finish_run(
    session_factory: sessionmaker[Session],
    run_id: UUID,
    totals: _Counts,
    finished: datetime,
    error: tuple[str, str] | None,
    covered: date | None = None,
) -> IngestionRunContract:
    with session_factory() as session:
        run = session.get_one(IngestionRunModel, run_id)
        if covered is not None:
            run.to_date = covered
        run.status = (RunStatus.FAILED if error else RunStatus.SUCCEEDED).value
        run.inserted, run.revised, run.unchanged = totals
        run.error_code, run.error_message = (error[0], error[1][:500]) if error else (None, None)
        run.finished_at_utc = finished
        session.commit()
        return run_to_contract(run)


def run_to_contract(run: IngestionRunModel) -> IngestionRunContract:
    return IngestionRunContract(
        run_id=run.run_id,
        source_id=run.source_id,
        instrument_id=run.instrument_id,
        timeframe=run.timeframe,
        from_date=run.from_date,
        to_date=run.to_date,
        status=RunStatus(run.status),
        inserted=run.inserted,
        revised=run.revised,
        unchanged=run.unchanged,
        error_code=run.error_code,
        error_message=run.error_message,
        started_at=as_utc(run.started_at_utc),
        finished_at=as_utc(run.finished_at_utc) if run.finished_at_utc else None,
    )


def _store_raw(session: Session, source_id: str, run_id: UUID, raw: RawResponse) -> UUID:
    digest = sha256(raw.body.encode()).hexdigest()
    lock(session, f"{source_id}:{raw.request_path}")  # Two runs must not both store it.
    known = session.scalar(
        select(RawPayloadModel.payload_id).where(
            RawPayloadModel.source_id == source_id,
            RawPayloadModel.request_path == raw.request_path,
            RawPayloadModel.body_sha256 == digest,
        )
    )
    if known is not None:
        return known
    payload_id = uuid4()
    session.add(
        RawPayloadModel(
            payload_id=payload_id,
            source_id=source_id,
            first_run_id=run_id,
            request_path=raw.request_path,
            body_sha256=digest,
            body=raw.body,
            fetched_at_utc=raw.fetched_at,
        )
    )
    return payload_id


def _store_bars(
    session: Session,
    request: BarRequest,
    raw: RawResponse,
    bars: Sequence[MarketBarContract],
    payload_id: UUID,
    current: datetime,
    source_id: str,
) -> _Counts:
    """Append new and changed bars; return (inserted, revised, unchanged)."""
    model: type[PriceBarEodModel] | type[PriceBarIntraday15mModel]
    key: Any
    if request.timeframe == "1d":
        model, key, key_name = PriceBarEodModel, PriceBarEodModel.trade_date_ist, "trade_date_ist"
        keys: list[Any] = [to_ist(bar.bar_timestamp).date() for bar in bars]
        first: Any = raw.from_date
        end: Any = raw.to_date + timedelta(days=1)
    else:
        model, key = PriceBarIntraday15mModel, PriceBarIntraday15mModel.bar_start_utc
        key_name = "bar_start_utc"
        keys = [bar.bar_timestamp for bar in bars]
        first, end = ist_midnight(raw.from_date), ist_midnight(raw.to_date + timedelta(days=1))

    lock_scale(session, request.instrument_id)
    # Two runs of one series must not both decide what the next revision is.
    lock(session, f"{source_id}:{request.instrument_id}:{request.timeframe}")

    refresh = newest_refresh(session, source_id, request.instrument_id)
    refreshing = refresh is not None and refresh.finished_at_utc is None
    asked_at = as_utc(refresh.requested_at_utc) if refresh is not None else None
    known_bars: dict[Any, tuple[int, tuple[Any, ...], datetime]] = {}
    stored = session.execute(
        select(
            key,
            model.revision,
            model.open,
            model.high,
            model.low,
            model.close,
            model.volume,
            model.adjustment_basis,
            model.ingested_at_utc,
        )
        .where(
            model.instrument_id == request.instrument_id,
            model.source_id == source_id,
            key >= first,
            key < end,
        )
        .order_by(model.revision)
    )
    for stamp, revision, *stored_values, ingested_at in stored:
        known = as_utc(stamp) if isinstance(stamp, datetime) else stamp
        known_bars[known] = (revision, tuple(stored_values), as_utc(ingested_at))

    if refresh is not None and refreshing and asked_at is not None:
        left_out = [
            to_ist(stamp).date() if isinstance(stamp, datetime) else stamp
            for stamp in known_bars.keys() - set(keys)
            if known_bars[stamp][2] <= asked_at
        ]
        if left_out:
            refresh.left_out_day = max(*left_out, refresh.left_out_day or date.min)

    rows: list[dict[str, Any]] = []
    changes: dict[date, tuple[Decimal, Decimal]] = {}  # Last changed close of each day.
    inserted = revised = unchanged = 0
    for stamp, bar in zip(keys, bars, strict=True):
        basis = bar.provenance.adjustment_basis
        values = (bar.open, bar.high, bar.low, bar.close, bar.volume, basis)
        previous = known_bars.get(stamp)
        if previous is not None and previous[1] == values:
            unchanged += 1
            continue
        if previous is None:
            inserted += 1
        else:
            revised += 1
            # During a full download, changes to bars from before it are expected.
            if not refreshing or asked_at is None or previous[2] > asked_at:
                changes[to_ist(bar.bar_timestamp).date()] = (previous[1][3], bar.close)
        rows.append(
            {
                "instrument_id": request.instrument_id,
                "source_id": source_id,
                key_name: stamp,
                "revision": previous[0] + 1 if previous else 1,
                "freshness_tier": bar.provenance.freshness_tier.value,
                "open": bar.open,
                "high": bar.high,
                "low": bar.low,
                "close": bar.close,
                "volume": bar.volume,
                "adjustment_basis": basis,
                "source_timestamp_utc": bar.provenance.source_timestamp,
                "ingested_at_utc": bar.provenance.ingestion_timestamp,
                "payload_id": payload_id,
            }
        )
    if rows:
        session.execute(insert(model), rows)
    if changes:
        events = load_events(session, request.instrument_id, to_ist(current).date())
        if is_rewritten(changes, {day: f for day, f in events.items() if f is not None}):
            # In this transaction, so nobody reads old and new scales as one series.
            sources = [feed for feed, _ in FEEDS] if source_id in dict(FEEDS) else [source_id]
            request_refresh(session, request.instrument_id, "REWRITTEN", current, sources)
    return inserted, revised, unchanged
