"""Portfolio public contracts: FIFO ledger and user-isolated accounts (Phase 6 H1–H3)."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class CostBasisMethod(StrEnum):
    """Lot-matching convention approved in ADR-004 (FIFO primary)."""

    FIFO = "FIFO"


class TransactionType(StrEnum):
    """Auditable ledger event classifications (REQ-035)."""

    BUY = "BUY"
    SELL = "SELL"
    DIVIDEND = "DIVIDEND"
    SPLIT = "SPLIT"
    BONUS = "BONUS"
    RIGHTS = "RIGHTS"
    FEE_TAX = "FEE_TAX"
    CORRECTION_TRANSFER = "CORRECTION_TRANSFER"


class PortfolioTransactionContract(BaseModel):
    """User-owned transaction contract referencing stable instrument_id."""

    model_config = ConfigDict(frozen=True)

    user_id: UUID
    account_id: UUID
    instrument_id: UUID
    transaction_type: TransactionType
    executed_at: datetime
    quantity: Decimal
    unit_price_inr: Decimal
    charges_inr: Decimal = Decimal("0")


class PortfolioPort(Protocol):
    """Boundary port enforcing strict user isolation over portfolio accounts and P&L."""

    def get_cost_basis_method(self) -> CostBasisMethod:
        """Return configured realized P&L lot-matching method."""
        ...
