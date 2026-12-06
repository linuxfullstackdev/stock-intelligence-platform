"""Instrument Master public contracts (Phase 2 C1, ADR-001)."""

from enum import StrEnum
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SecurityType(StrEnum):
    """Distinct Indian capital-market instrument classifications (MASTER_BLUEPRINT Sec 2.1)."""

    EQUITY = "EQUITY"
    ETF = "ETF"
    INDEX = "INDEX"
    MUTUAL_FUND = "MUTUAL_FUND"
    REIT_INVIT = "REIT_INVIT"


class InstrumentContract(BaseModel):
    """Immutable cross-domain instrument identity (symbols/names are mutable attributes)."""

    model_config = ConfigDict(frozen=True)

    instrument_id: UUID
    isin: str | None = Field(default=None, min_length=12, max_length=12)
    exchange: str = Field(default="NSE", min_length=1)
    symbol: str = Field(min_length=1)
    security_type: SecurityType
    is_active: bool = True


class InstrumentMasterPort(Protocol):
    """Boundary interface to resolve stable internal instrument IDs."""

    def resolve_by_symbol(self, exchange: str, symbol: str) -> InstrumentContract | None:
        """Resolve an active exchange symbol to its stable InstrumentContract."""
        ...
