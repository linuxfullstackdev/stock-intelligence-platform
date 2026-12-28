"""Instrument Master public contracts (Phase 2 C1, ADR-001)."""

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Protocol, Self
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from sip_platform.domains.instruments.isin import normalize_isin
from sip_platform.shared_finance.provenance import ProvenanceStamp
from sip_platform.shared_finance.timezones import to_ist


def _normalize_code(raw: str) -> str:
    return raw.strip().upper()


def _normalize_required_code(raw: str) -> str:
    cleaned = _normalize_code(raw)
    if not cleaned:
        raise ValueError("Value cannot be blank.")
    return cleaned


def _normalize_name(raw: str) -> str:
    cleaned = " ".join(raw.split())
    if not cleaned:
        raise ValueError("Name cannot be blank.")
    return cleaned


Isin = Annotated[str, AfterValidator(normalize_isin)]
RequiredCode = Annotated[str, Field(max_length=32), AfterValidator(_normalize_required_code)]
SeriesCode = Annotated[str, Field(max_length=16), AfterValidator(_normalize_code)]
InstrumentName = Annotated[str, Field(max_length=255), AfterValidator(_normalize_name)]


class SecurityType(StrEnum):
    """Distinct Indian capital-market instrument classifications (MASTER_BLUEPRINT Sec 2.1)."""

    EQUITY = "EQUITY"
    ETF = "ETF"
    INDEX = "INDEX"
    MUTUAL_FUND = "MUTUAL_FUND"
    REIT_INVIT = "REIT_INVIT"


class ListingStatus(StrEnum):
    """Trading state of one exchange listing."""

    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    DELISTED = "DELISTED"


class InstrumentContract(BaseModel):
    """Stable instrument identity joined to one listing (symbols and names are mutable)."""

    model_config = ConfigDict(frozen=True)

    instrument_id: UUID
    isin: str | None = Field(default=None, min_length=12, max_length=12)
    exchange: str = Field(default="NSE", min_length=1)
    symbol: str = Field(min_length=1)
    series: str = ""
    name: str | None = None
    security_type: SecurityType
    status: ListingStatus = ListingStatus.ACTIVE
    is_active: bool = True
    is_synthetic: bool = False


class InstrumentPage(BaseModel):
    """Bounded page of current listings; `total` counts all matches."""

    model_config = ConfigDict(frozen=True)

    items: tuple[InstrumentContract, ...]
    total: int = Field(ge=0)
    limit: int
    offset: int


class VersionPeriod(BaseModel):
    """Validity interval [valid_from, valid_to) and source of one historical value."""

    model_config = ConfigDict(frozen=True)

    valid_from: date
    valid_to: date | None
    source_id: str
    source_timestamp: datetime
    ingestion_timestamp: datetime


class IsinVersion(VersionPeriod):
    """ISIN held by an instrument during one interval."""

    isin: str


class NameVersion(VersionPeriod):
    """Name held by an instrument during one interval."""

    name: str


class ListingVersion(VersionPeriod):
    """Exchange listing details during one interval."""

    exchange: str
    symbol: str
    series: str
    status: ListingStatus


class InstrumentHistory(BaseModel):
    """Full identity history, each list ordered oldest first."""

    model_config = ConfigDict(frozen=True)

    instrument_id: UUID
    security_type: SecurityType
    is_synthetic: bool
    isins: tuple[IsinVersion, ...]
    names: tuple[NameVersion, ...]
    listings: tuple[ListingVersion, ...]


class InstrumentSnapshotRow(BaseModel):
    """One listing as reported by a source on the snapshot date."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: RequiredCode
    series: SeriesCode = ""
    name: InstrumentName
    security_type: SecurityType
    isin: Isin | None = None
    status: ListingStatus = ListingStatus.ACTIVE


class InstrumentSnapshot(BaseModel):
    """A source's view of one exchange on one date."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    exchange: RequiredCode
    as_of: date
    provenance: ProvenanceStamp
    rows: tuple[InstrumentSnapshotRow, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _reject_future_date(self) -> Self:
        """A wrong future date would make every later snapshot look stale."""
        if self.as_of > to_ist(self.provenance.ingestion_timestamp).date():
            raise ValueError("Snapshot date cannot be after its ingestion date.")
        return self


class ConflictReason(StrEnum):
    """Why a snapshot row was left unapplied for a person to review."""

    DUPLICATE_ROW = "DUPLICATE_ROW"
    INCONSISTENT_ROWS = "INCONSISTENT_ROWS"
    MISSING_ISIN = "MISSING_ISIN"
    UNEXPECTED_ISIN = "UNEXPECTED_ISIN"
    ISIN_CHANGED = "ISIN_CHANGED"
    SYMBOL_IN_USE = "SYMBOL_IN_USE"
    SYMBOL_REUSED = "SYMBOL_REUSED"
    DELISTED_SYMBOL_MISMATCH = "DELISTED_SYMBOL_MISMATCH"
    SECURITY_TYPE_CHANGED = "SECURITY_TYPE_CHANGED"
    SYNTHETIC_MIX = "SYNTHETIC_MIX"
    STALE_SNAPSHOT = "STALE_SNAPSHOT"


class ReconciliationConflict(BaseModel):
    """Snapshot row that was not applied, with its reason."""

    model_config = ConfigDict(frozen=True)

    symbol: str
    series: str
    isin: str | None
    reason: ConflictReason
    instrument_id: UUID | None = None


class ReconciliationReport(BaseModel):
    """Outcome of one reconciliation run."""

    model_config = ConfigDict(frozen=True)

    created: int
    updated: int
    unchanged: int
    conflicts: tuple[ReconciliationConflict, ...]
    missing: tuple[InstrumentContract, ...]


class InstrumentMasterPort(Protocol):
    """Boundary interface to resolve stable internal instrument IDs."""

    def resolve_by_symbol(
        self,
        session: Session,
        exchange: str,
        symbol: str,
        *,
        series: str | None = None,
        as_of: date | None = None,
    ) -> InstrumentContract | None:
        """Resolve a symbol, today or on a past date, to its stable InstrumentContract."""
        ...

    def get_instrument(self, session: Session, instrument_id: UUID) -> InstrumentContract:
        """Return the current identity of an instrument."""
        ...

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
        """Page through current listings. An instrument with several listings appears in each."""
        ...

    def apply_snapshot(
        self, session: Session, snapshot: InstrumentSnapshot
    ) -> ReconciliationReport:
        """Reconcile a source's list. The caller commits."""
        ...
