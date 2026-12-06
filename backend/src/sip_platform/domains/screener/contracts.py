"""Stock Screener public contracts: allowlisted typed DSL (Phase 3 E1–E5)."""

from decimal import Decimal
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class FilterOperator(StrEnum):
    """Allowlisted screener comparison operators (REQ-015, REQ-018)."""

    EQ = "eq"
    NEQ = "neq"
    GT = "gt"
    LT = "lt"
    BETWEEN = "between"
    PCT_CHANGE = "pct_change"
    RANK_PERCENTILE = "rank_percentile"


class FilterPredicateContract(BaseModel):
    """Typed filter clause validated against allowlisted registry fields (never raw SQL)."""

    model_config = ConfigDict(frozen=True)

    field_key: str = Field(min_length=1, pattern="^[a-z][a-z0-9_]*$")
    operator: FilterOperator
    values: tuple[Decimal | str, ...] = Field(min_length=1, max_length=2)


class ScreenerPort(Protocol):
    """Boundary port for bounded parameterized screener execution (E1–E2)."""

    def execute_predicates(
        self,
        predicates: tuple[FilterPredicateContract, ...],
        *,
        limit: int = 100,
    ) -> tuple[UUID, ...]:
        """Return matched instrument IDs within bounded query limits."""
        ...
