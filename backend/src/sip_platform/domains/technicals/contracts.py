"""Technical Analysis public contracts (Phase 4 F2–F4, REQ-088)."""

from datetime import datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from sip_platform.shared_finance.provenance import MissingReason, ProvenanceStamp


class IndicatorValueContract(BaseModel):
    """Numeric indicator observation distinct from boolean signal rules (REQ-088)."""

    model_config = ConfigDict(frozen=True)

    instrument_id: UUID
    indicator_key: str = Field(min_length=1)
    observed_at: datetime
    value: Decimal | None
    missing_reason: MissingReason | None = None
    provenance: ProvenanceStamp


class TechnicalsPort(Protocol):
    """Boundary port computing split-safe indicator series."""

    def compute_series(
        self,
        instrument_id: UUID,
        indicator_key: str,
        period: int,
    ) -> tuple[IndicatorValueContract, ...]:
        """Compute deterministic indicator series with explicit warm-up nulls."""
        ...
