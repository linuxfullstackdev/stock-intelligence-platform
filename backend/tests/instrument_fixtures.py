"""SYNTHETIC instrument fixtures. Names, symbols and ISINs are invented, not real securities."""

from datetime import UTC, date, datetime

from sqlalchemy.orm import Session, sessionmaker

from sip_platform.core.database import Base, create_db_engine
from sip_platform.domains.accounts_ops import models as _accounts_models  # noqa: F401
from sip_platform.domains.instruments import models as _instrument_models  # noqa: F401
from sip_platform.domains.instruments.contracts import (
    InstrumentSnapshot,
    InstrumentSnapshotRow,
    ListingStatus,
    SecurityType,
)
from sip_platform.shared_finance.provenance import FreshnessTier, ProvenanceStamp

ISIN_A = "INE000A01004"
ISIN_B = "INE000B01002"
ISIN_C = "INE000C01000"
ISIN_A2 = "INE000A02002"
DAY_1 = date(2026, 1, 5)
DAY_2 = date(2026, 2, 5)
DAY_3 = date(2026, 3, 5)


def build_session_factory() -> sessionmaker[Session]:
    engine = create_db_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def row(
    symbol: str,
    isin: str | None,
    *,
    name: str | None = None,
    series: str = "EQ",
    security_type: SecurityType = SecurityType.EQUITY,
    status: ListingStatus = ListingStatus.ACTIVE,
) -> InstrumentSnapshotRow:
    return InstrumentSnapshotRow(
        symbol=symbol,
        series=series,
        name=name or f"Synthetic {isin or symbol} Ltd",
        security_type=security_type,
        isin=isin,
        status=status,
    )


def index_row(
    symbol: str, *, status: ListingStatus = ListingStatus.ACTIVE
) -> InstrumentSnapshotRow:
    return row(symbol, None, series="", security_type=SecurityType.INDEX, status=status)


def snapshot(
    as_of: date,
    *rows: InstrumentSnapshotRow,
    exchange: str = "NSE",
    tier: FreshnessTier = FreshnessTier.SYNTHETIC,
) -> InstrumentSnapshot:
    return InstrumentSnapshot(
        exchange=exchange,
        as_of=as_of,
        provenance=ProvenanceStamp(
            source_id="synthetic_dev_fixture",
            freshness_tier=tier,
            source_timestamp=datetime(as_of.year, as_of.month, as_of.day, 12, 30, tzinfo=UTC),
            ingestion_timestamp=datetime(as_of.year, as_of.month, as_of.day, 13, 0, tzinfo=UTC),
        ),
        rows=rows,
    )
