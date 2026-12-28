"""Source-registry rows for tests. They copy the seeds in the 0003 migration."""

from datetime import UTC, date, datetime
from uuid import UUID

from sip_platform.domains.market_data.contracts import (
    ApprovalStatus,
    DataSourceContract,
    PermittedUse,
    RateLimit,
)
from sip_platform.domains.market_data.models import DataSourceModel
from sip_platform.shared_finance.provenance import FreshnessTier

OHLCV = ("open", "high", "low", "close", "volume")


def source_row(source_id: str, **overrides: object) -> DataSourceModel:
    synthetic = source_id == "synthetic_dev_fixture"
    values: dict[str, object] = {
        "source_id": source_id,
        "provider_id": "synthetic" if synthetic else "upstox",
        "name": f"Test {source_id}",
        "licence_type": "NONE" if synthetic else "BROKER_API_TERMS",
        "permitted_use": "SYNTHETIC_DEV" if synthetic else "PERSONAL_ONLY",
        "freshness_tier": "SYNTHETIC" if synthetic else "EOD",
        "coverage": "Test coverage",
        "fields_allowed": list(OHLCV),
        "rate_limits": [{"max_requests": 50, "per_seconds": 1}],
        "attribution_text": "Test attribution",
        "terms_url": None,
        "terms_note": "Test note",
        "approval_status": "APPROVED" if synthetic else "PENDING",
    }
    return DataSourceModel(**{**values, **overrides})


def upstox_source(**overrides: object) -> DataSourceContract:
    values: dict[str, object] = {
        "source_id": "upstox_eod",
        "provider_id": "upstox",
        "name": "Upstox daily candles",
        "licence_type": "BROKER_API_TERMS",
        "permitted_use": PermittedUse.PERSONAL_ONLY,
        "freshness_tier": FreshnessTier.EOD,
        "attribution_text": "Market data: Upstox API",
        "terms_url": None,
        "terms_note": "Test note",
        "coverage": "Test coverage",
        "fields_allowed": OHLCV,
        "rate_limits": (RateLimit(max_requests=50, per_seconds=1),),
        "ai_use_allowed": False,
        "approval_status": ApprovalStatus.APPROVED,
        "terms_checked_on": date(2026, 1, 5),
        "approved_at": datetime(2026, 1, 5, tzinfo=UTC),
    }
    return DataSourceContract.model_validate({**values, **overrides})


UNKNOWN_USER = UUID("00000000-0000-0000-0000-000000000999")
