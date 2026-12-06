"""Mutual Fund Screener public contracts (Phase 5 G1–G3, REQ-032, REQ-089)."""

from enum import StrEnum
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class FundPlan(StrEnum):
    """Mutual fund distribution plan (never merged across comparisons)."""

    DIRECT = "DIRECT"
    REGULAR = "REGULAR"


class FundOption(StrEnum):
    """Mutual fund payout option (never merged across comparisons)."""

    GROWTH = "GROWTH"
    IDCW = "IDCW"


class MutualFundIdentityContract(BaseModel):
    """Distinct scheme/plan/option identity contract (REQ-032)."""

    model_config = ConfigDict(frozen=True)

    scheme_variant_id: UUID
    amfi_code: str = Field(min_length=1)
    plan: FundPlan
    option: FundOption
    benchmark_uses_tri: bool = True


class MutualFundsPort(Protocol):
    """Boundary port for scheme/plan/option resolution and TRI-aligned analytics."""

    def get_scheme_variant(self, scheme_variant_id: UUID) -> MutualFundIdentityContract | None:
        """Resolve distinct mutual-fund variant metadata."""
        ...
