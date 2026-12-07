"""Fundamental Research public contracts (Phase 2 D1–D3, ADR-004)."""

from decimal import Decimal
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from sip_platform.shared_finance.provenance import MissingReason, ProvenanceStamp, StatementBasis


class FormulaDefinitionContract(BaseModel):
    """Versioned formula registry metadata (REQ-024, D2)."""

    model_config = ConfigDict(frozen=True)

    formula_key: str = Field(min_length=1)
    version: int = Field(ge=1)
    unit: str = Field(min_length=1)
    period_convention: str = Field(min_length=1)
    statement_basis: StatementBasis


class FundamentalMetricContract(BaseModel):
    """Computed financial metric preserving null semantics and statement basis."""

    model_config = ConfigDict(frozen=True)

    instrument_id: UUID
    formula_key: str
    formula_version: int = Field(ge=1)
    statement_basis: StatementBasis
    value: Decimal | None
    missing_reason: MissingReason | None = None
    provenance: ProvenanceStamp


class FundamentalsPort(Protocol):
    """Boundary port exposing versioned fundamental metrics without raw DB leakage."""

    def get_metric(
        self,
        instrument_id: UUID,
        formula_key: str,
        preferred_basis: StatementBasis = StatementBasis.CONSOLIDATED,
    ) -> FundamentalMetricContract:
        """Return a fundamental metric, preserving null/missing reason codes."""
        ...
