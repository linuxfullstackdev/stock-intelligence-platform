"""Instrument Master FastAPI router skeleton."""

from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.instruments.service import InstrumentMasterService

router = build_domain_status_router("instruments", InstrumentMasterService)
