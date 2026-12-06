"""Data provenance, freshness isolation, and explicit null/missing semantics (ADR-004, REQ-055, REQ-056)."""

from collections.abc import Iterable
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from sip_platform.core.exceptions import MixedFreshnessTierError, ProvenanceError


class FreshnessTier(StrEnum):
    """Distinct market-data latency classifications that must never be mixed silently."""

    EOD = "EOD"
    DELAYED_15M = "DELAYED_15M"
    LIVE = "LIVE"
    SYNTHETIC = "SYNTHETIC"


class StatementBasis(StrEnum):
    """Financial statement reporting scope (never silently mixed in peer comparisons)."""

    CONSOLIDATED = "CONSOLIDATED"
    STANDALONE = "STANDALONE"


class MissingReason(StrEnum):
    """Explicit reason codes explaining why a derived metric or observation is None."""

    NOT_REPORTED = "NOT_REPORTED"
    INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"
    ZERO_DENOMINATOR = "ZERO_DENOMINATOR"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"


class ProvenanceStamp(BaseModel):
    """Immutable source/timestamp/freshness metadata attached to market or derived records."""

    model_config = ConfigDict(frozen=True)

    source_id: str = Field(min_length=1)
    freshness_tier: FreshnessTier
    source_timestamp: datetime
    ingestion_timestamp: datetime
    adjustment_basis: str = Field(default="RAW", min_length=1)

    @field_validator("source_timestamp", "ingestion_timestamp")
    @classmethod
    def _validate_tz_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Provenance timestamps must be timezone-aware.")
        return value


def assert_single_freshness_tier(stamps: Iterable[ProvenanceStamp]) -> FreshnessTier:
    """Ensure a series or calculation uses exactly one FreshnessTier (never mixes EOD/Delayed/Live/Synthetic)."""
    tiers = {stamp.freshness_tier for stamp in stamps}
    if not tiers:
        raise ProvenanceError("Cannot verify freshness tier for an empty provenance collection.")
    if len(tiers) > 1:
        ordered = ", ".join(sorted(tier.value for tier in tiers))
        raise MixedFreshnessTierError(
            f"Silent mixing of freshness tiers is forbidden: encountered [{ordered}]."
        )
    return next(iter(tiers))
