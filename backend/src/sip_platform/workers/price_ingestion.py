"""Worker entry points for the price download (C3) and data-quality check (C5)."""

import httpx

from sip_platform.core.config import Settings
from sip_platform.core.database import create_session_factory
from sip_platform.domains.instruments.service import InstrumentMasterService
from sip_platform.domains.market_data.jobs import run_latest_price_job, run_price_job
from sip_platform.domains.market_data.quality import run_quality_check


def ingest_prices_once(settings: Settings) -> dict[str, object]:
    """Run the job once and return its counts."""
    if not settings.price_ingestion_enabled:
        return {"outcome": "disabled"}
    if not settings.database_url:
        raise RuntimeError("SIP_DATABASE_URL is not set.")
    factory = create_session_factory(settings.database_url)
    try:
        with httpx.Client() as client:
            return run_price_job(factory, InstrumentMasterService(), settings, client)._asdict()
    finally:
        factory.kw["bind"].dispose()


def refresh_latest_once(settings: Settings) -> str:
    """Refresh the latest prices if they are due."""
    if not settings.price_ingestion_enabled:
        return "disabled"
    if not settings.database_url:
        raise RuntimeError("SIP_DATABASE_URL is not set.")
    factory = create_session_factory(settings.database_url)
    try:
        with httpx.Client() as client:
            return run_latest_price_job(factory, InstrumentMasterService(), settings, client)
    finally:
        factory.kw["bind"].dispose()


def check_quality_once(settings: Settings) -> str:
    """Write today's data-quality reports if they are due."""
    if not settings.database_url:
        raise RuntimeError("SIP_DATABASE_URL is not set.")
    factory = create_session_factory(settings.database_url)
    try:
        return run_quality_check(factory, InstrumentMasterService())
    finally:
        factory.kw["bind"].dispose()
