"""Canonical 5-layer data classification and 12-domain modular monolith registry (ADR-002)."""

from dataclasses import dataclass
from enum import StrEnum


class DataLayer(StrEnum):
    """Distinct persistence and domain boundaries mandated by ADR-002 and REQ-082."""

    MASTER_REFERENCE = "master_reference"
    RAW_OBSERVATION = "raw_observation"
    NORMALIZED = "normalized"
    DERIVED = "derived"
    USER_OWNED = "user_owned"


@dataclass(frozen=True, slots=True)
class DomainDescriptor:
    """Metadata describing one isolated domain module inside the modular monolith."""

    key: str
    display_name: str
    phase: int
    data_layers: tuple[DataLayer, ...]
    has_external_adapters: bool
    summary: str


DOMAIN_REGISTRY: tuple[DomainDescriptor, ...] = (
    DomainDescriptor(
        key="accounts_ops",
        display_name="Accounts & Operations",
        phase=1,
        data_layers=(DataLayer.USER_OWNED, DataLayer.MASTER_REFERENCE),
        has_external_adapters=False,
        summary="Authentication/RBAC boundary, audit logging, and operational data-health views.",
    ),
    DomainDescriptor(
        key="instruments",
        display_name="Instrument Master",
        phase=2,
        data_layers=(DataLayer.MASTER_REFERENCE,),
        has_external_adapters=False,
        summary="Opaque internal instrument IDs, ISIN mapping, exchange/symbol/series history.",
    ),
    DomainDescriptor(
        key="market_data",
        display_name="Market Data & Corporate Actions",
        phase=2,
        data_layers=(DataLayer.RAW_OBSERVATION, DataLayer.NORMALIZED),
        has_external_adapters=True,
        summary=(
            "Licensed provider adapters, source registry, EOD/15m bars, and CA adjustments."
        ),
    ),
    DomainDescriptor(
        key="fundamentals",
        display_name="Fundamental Research",
        phase=2,
        data_layers=(DataLayer.RAW_OBSERVATION, DataLayer.NORMALIZED, DataLayer.DERIVED),
        has_external_adapters=False,
        summary=(
            "Consolidated/standalone statement lineage, 25+ formula registry, valuation history."
        ),
    ),
    DomainDescriptor(
        key="screener",
        display_name="Stock Screener",
        phase=3,
        data_layers=(DataLayer.DERIVED, DataLayer.USER_OWNED),
        has_external_adapters=False,
        summary=(
            "Allowlisted typed filter DSL, safe parameterized execution, saved screens, alerts."
        ),
    ),
    DomainDescriptor(
        key="technicals",
        display_name="Technical Analysis",
        phase=4,
        data_layers=(DataLayer.DERIVED, DataLayer.USER_OWNED),
        has_external_adapters=False,
        summary=(
            "Split-safe indicator series (SMA/EMA/RSI/MACD/ATR/ADX/BB/VWAP) separate from rules."
        ),
    ),
    DomainDescriptor(
        key="mutual_funds",
        display_name="Mutual Fund Screener",
        phase=5,
        data_layers=(DataLayer.MASTER_REFERENCE, DataLayer.RAW_OBSERVATION, DataLayer.DERIVED),
        has_external_adapters=False,
        summary=(
            "Distinct scheme/Direct-Regular/Growth-IDCW identity, NAV lineage, and TRI analytics."
        ),
    ),
    DomainDescriptor(
        key="portfolio",
        display_name="Portfolio",
        phase=6,
        data_layers=(DataLayer.USER_OWNED, DataLayer.DERIVED),
        has_external_adapters=False,
        summary="User-isolated multi-account transaction ledger, FIFO lots, XIRR, and CSV imports.",
    ),
    DomainDescriptor(
        key="trading_lab",
        display_name="Trading Lab",
        phase=7,
        data_layers=(DataLayer.USER_OWNED, DataLayer.DERIVED),
        has_external_adapters=False,
        summary=(
            "Versioned strategy schemas, point-in-time backtesting without leakage, walk-forward."
        ),
    ),
    DomainDescriptor(
        key="ai_research",
        display_name="AI Research",
        phase=8,
        data_layers=(DataLayer.RAW_OBSERVATION, DataLayer.DERIVED, DataLayer.USER_OWNED),
        has_external_adapters=True,
        summary=(
            "Evidence registry, BYOK/Ollama adapters, opt-in privacy gates, and cited output."
        ),
    ),
    DomainDescriptor(
        key="academy",
        display_name="Academy (LMS)",
        phase=9,
        data_layers=(DataLayer.MASTER_REFERENCE, DataLayer.USER_OWNED),
        has_external_adapters=False,
        summary=(
            "Learning paths, courses/modules/lessons, quizzes, bookmarks, and ES/PG fallback."
        ),
    ),
    DomainDescriptor(
        key="journal",
        display_name="Trade Journal",
        phase=9,
        data_layers=(DataLayer.USER_OWNED, DataLayer.DERIVED),
        has_external_adapters=False,
        summary=(
            "Private pre/post-trade journaling, behavioural tags, attachments, and analytics."
        ),
    ),
)

_DESCRIPTOR_BY_KEY: dict[str, DomainDescriptor] = {item.key: item for item in DOMAIN_REGISTRY}


def get_domain_descriptor(key: str) -> DomainDescriptor:
    """Return descriptor metadata for a registered domain key."""
    if key not in _DESCRIPTOR_BY_KEY:
        raise KeyError(f"Unknown domain module key: {key!r}")
    return _DESCRIPTOR_BY_KEY[key]
