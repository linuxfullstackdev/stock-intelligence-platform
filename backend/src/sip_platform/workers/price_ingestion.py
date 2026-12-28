"""Worker entry point for the scheduled price download (C3)."""

import httpx

from sip_platform.core.config import Settings
from sip_platform.core.database import create_session_factory
from sip_platform.domains.instruments.service import InstrumentMasterService
from sip_platform.domains.market_data.jobs import run_price_job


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
