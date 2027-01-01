"""Market Data & Corporate Actions public contracts (Phase 2 C2–C5, ADR-004)."""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Literal, Protocol, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from sip_platform.shared_finance.provenance import FreshnessTier, ProvenanceStamp
from sip_platform.shared_finance.timezones import to_ist


class PermittedUse(StrEnum):
    """Vendor licensing constraints tracked in source_registry (ADR-004)."""

    PERSONAL_ONLY = "PERSONAL_ONLY"
    COMMERCIAL = "COMMERCIAL"
    SYNTHETIC_DEV = "SYNTHETIC_DEV"
    UNCONFIRMED = "UNCONFIRMED"


class DataSourceLicenceContract(BaseModel):
    """Source registry metadata governing permitted fields, caching TTL, and attribution."""

    model_config = ConfigDict(frozen=True)

    source_id: str = Field(min_length=1)
    permitted_use: PermittedUse
    freshness_tier: FreshnessTier
    attribution_text: str = Field(min_length=1)
    retention_ttl_days: int | None = Field(default=None, ge=1)


class ApprovalStatus(StrEnum):
    """Owner decision on a source. Only APPROVED sources may be fetched."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REVOKED = "REVOKED"


class RateLimit(BaseModel):
    """At most `max_requests` in any `per_seconds` window."""

    model_config = ConfigDict(frozen=True)

    max_requests: int = Field(ge=1)
    per_seconds: int = Field(ge=1)


class DataSourceContract(DataSourceLicenceContract):
    """One registered feed. A provider with several feeds has one entry for each."""

    provider_id: str
    name: str
    licence_type: str
    terms_url: str | None
    terms_note: str
    coverage: str
    fields_allowed: tuple[str, ...]
    rate_limits: tuple[RateLimit, ...]
    ai_use_allowed: bool
    approval_status: ApprovalStatus
    terms_checked_on: date | None
    approved_at: datetime | None


class SourceApprovalRequest(BaseModel):
    """An admin's statement that they read the source's current terms."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    terms_checked_on: date
    confirms_terms_allow_use: Literal[True]


class BarQuery(BaseModel):
    """Trading days (India time) of one instrument, both dates included."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    instrument_id: UUID
    timeframe: Literal["15m", "1d"]
    from_date: date
    to_date: date

    @model_validator(mode="after")
    def _check_order(self) -> Self:
        if self.from_date > self.to_date:
            raise ValueError("from_date cannot be after to_date.")
        return self


class BarRequest(BarQuery):
    """Completed trading days to fetch from a provider, which knows the instrument by ISIN."""

    isin: str = Field(pattern="^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


class MarketBarContract(BaseModel):
    """Normalized OHLCV bar contract carrying Decimal prices and mandatory provenance."""

    model_config = ConfigDict(frozen=True)

    instrument_id: UUID
    bar_timestamp: datetime
    timeframe: str = Field(pattern="^(15m|1d)$")
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int = Field(ge=0)
    provenance: ProvenanceStamp


class RunStatus(StrEnum):
    """State of one ingestion run."""

    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class IngestionRunContract(BaseModel):
    """What one run fetched and stored. It never contains prices."""

    model_config = ConfigDict(frozen=True)

    run_id: UUID
    source_id: str
    instrument_id: UUID
    timeframe: str
    from_date: date
    to_date: date
    status: RunStatus
    inserted: int = Field(ge=0)
    revised: int = Field(ge=0)
    unchanged: int = Field(ge=0)
    error_code: str | None
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None


class SecurityListRunContract(BaseModel):
    """What one load of the security list changed, and what it could not apply."""

    model_config = ConfigDict(frozen=True)

    run_id: UUID
    source_id: str
    status: RunStatus
    as_of: date | None
    created: int = Field(ge=0)
    updated: int = Field(ge=0)
    unchanged: int = Field(ge=0)
    conflicts: int = Field(ge=0)
    missing: int = Field(ge=0)
    skipped: int = Field(ge=0)
    details: dict[str, Any]
    error_code: str | None
    error_message: str | None
    started_at: datetime
    finished_at: datetime


class LatestPriceContract(BaseModel):
    """Newest known price. The source time is the last trade; the day figures are its day's.

    Day figures are None when the security had not traded on the day it was asked for.
    """

    model_config = ConfigDict(frozen=True)

    instrument_id: UUID
    last_price: Decimal
    trade_date: date
    open: Decimal | None
    high: Decimal | None
    low: Decimal | None
    volume: int | None
    day_unfinished: bool
    is_old: bool
    provenance: ProvenanceStamp


class LatestPriceRunContract(BaseModel):
    """What one refresh of the latest prices did. It never contains prices."""

    model_config = ConfigDict(frozen=True)

    run_id: UUID
    status: RunStatus
    priced: int = Field(ge=0)
    not_priced: int = Field(ge=0)
    rejected: int = Field(ge=0)
    error_code: str | None
    error_message: str | None
    started_at: datetime
    finished_at: datetime


class QualityIssueKind(StrEnum):
    """What a data-quality report can find about one security."""

    NEVER_PRICED = "NEVER_PRICED"
    OUT_OF_DATE = "OUT_OF_DATE"
    MISSING_DAYS = "MISSING_DAYS"
    SHORT_DAYS = "SHORT_DAYS"
    LARGE_MOVES = "LARGE_MOVES"


class QualityReportContract(BaseModel):
    """Totals of one feed's daily check. `weekdays_since` shows if a whole feed went quiet."""

    model_config = ConfigDict(frozen=True)

    source_id: str
    timeframe: str
    checked_on: date
    created_at: datetime
    latest_trading_day: date | None
    weekdays_since: int | None
    securities: int
    trading_days: int
    never_priced: int
    out_of_date: int
    missing_days: int
    short_days: int
    large_moves: int
    corrected_bars: int


class QualityIssueContract(BaseModel):
    """One kind of finding for one security, newest date first. It has no prices."""

    model_config = ConfigDict(frozen=True)

    instrument_id: UUID
    kind: QualityIssueKind
    count: int
    dates: tuple[date, ...]


class QualityIssuePage(BaseModel):
    """Bounded page of findings from the newest report."""

    model_config = ConfigDict(frozen=True)

    report: QualityReportContract
    items: tuple[QualityIssueContract, ...]
    total: int = Field(ge=0)
    limit: int
    offset: int


class IngestionRunPage(BaseModel):
    """Bounded page of runs, newest first; `total` counts all matches."""

    model_config = ConfigDict(frozen=True)

    items: tuple[IngestionRunContract, ...]
    total: int = Field(ge=0)
    limit: int
    offset: int


class CorporateActionKind(StrEnum):
    """Only splits and bonuses change prices. The others are kept as records."""

    SPLIT = "SPLIT"
    BONUS = "BONUS"
    DIVIDEND = "DIVIDEND"
    RIGHTS = "RIGHTS"
    OTHER = "OTHER"


class CorporateActionContract(BaseModel):
    """One recorded event. `price_factor` is None when it does not change prices or is unusable."""

    model_config = ConfigDict(frozen=True)

    action_id: UUID
    instrument_id: UUID
    kind: CorporateActionKind
    ex_date: date
    ratio: str | None
    price_factor: str | None
    dividend_per_share: Decimal | None
    recorded_by_owner: bool
    source_url: str | None
    reason: str | None
    recorded_at: datetime
    withdrawn_at: datetime | None


class AdjustmentCheckContract(BaseModel):
    """Whether one feed's prices were already adjusted for an ex-date, and how that was decided."""

    model_config = ConfigDict(frozen=True)

    source_id: str
    ex_date: date
    price_factor: str | None
    state: str
    method: str
    formula_version: str
    checked_at: datetime


class CorporateActionsContract(BaseModel):
    """Everything known about one security's events."""

    model_config = ConfigDict(frozen=True)

    instrument_id: UUID
    records_from: date | None
    last_read_at: datetime | None
    actions: tuple[CorporateActionContract, ...]
    checks: tuple[AdjustmentCheckContract, ...]


class PriceBreakContract(BaseModel):
    """An unexplained jump in daily prices. `ratio` is the open over the previous close."""

    model_config = ConfigDict(frozen=True)

    instrument_id: UUID
    day: date
    previous_day: date
    ratio: Decimal
    found_at: datetime


class PriceBreakPage(BaseModel):
    """Bounded page of open jumps, newest day first."""

    model_config = ConfigDict(frozen=True)

    items: tuple[PriceBreakContract, ...]
    total: int = Field(ge=0)
    limit: int
    offset: int


class _OwnerStatement(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    reason: str = Field(min_length=5, max_length=500)


_SourceUrl = Field(max_length=500, pattern=r"^https://[^\s]+$")


class OwnerActionRequest(_OwnerStatement):
    """A split or bonus the provider did not list. The ratio is written as in its notices.

    Split: new face value to old face value. Bonus: new shares to shares held.
    """

    instrument_id: UUID
    kind: Literal[CorporateActionKind.SPLIT, CorporateActionKind.BONUS]
    ex_date: date
    ratio: str = Field(max_length=32)
    source_url: str = _SourceUrl


class OwnerCheckRequest(_OwnerStatement):
    """The owner settles an event that the tests could not."""

    instrument_id: UUID
    ex_date: date
    already_adjusted: bool
    source_url: str = _SourceUrl


class OwnerMoveRequest(_OwnerStatement):
    """The owner says whether a jump was a real price move. False takes an earlier answer back."""

    instrument_id: UUID
    day: date
    is_real: bool


class PriceSeriesContract(BaseModel):
    """Prices of one security on one scale, with what is known about that scale.

    Indicators and returns may use `comparable_bars` only. `comparable_from` is None when no bar
    can be used. Events before `records_from` are found only if they left a large jump.
    """

    model_config = ConfigDict(frozen=True)

    bars: tuple[MarketBarContract, ...]
    adjustment_basis: Literal["SPLIT_BONUS_ADJUSTED", "UNCONFIRMED"]
    comparable_from: date | None
    breaks: tuple[date, ...]
    records_from: date | None
    applied_events: tuple[AdjustmentCheckContract, ...]
    formula_version: str

    @property
    def comparable_bars(self) -> tuple[MarketBarContract, ...]:
        first = self.comparable_from
        if first is None:
            return ()
        return tuple(bar for bar in self.bars if to_ist(bar.bar_timestamp).date() >= first)


class MarketDataPort(Protocol):
    """Boundary port exposed by market_data to downstream technicals/screener/trading_lab."""

    def get_bars(
        self, session: Session, query: BarQuery, *, source_id: str, viewer_user_id: UUID
    ) -> tuple[MarketBarContract, ...]:
        """Return bars as received from one source, oldest first, if this user may see it.

        Their scale can differ before and after a split. Use `get_series` to calculate anything.
        """
        ...

    def get_series(
        self, session: Session, query: BarQuery, *, source_id: str, viewer_user_id: UUID
    ) -> PriceSeriesContract:
        """Return bars adjusted for splits and bonuses, and from which day they are comparable."""
        ...
