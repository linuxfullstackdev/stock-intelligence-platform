"""Trade Journal public contracts: private-by-default trade logs (Phase 9 L1–L2)."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class JournalEntryContract(BaseModel):
    """Private-by-default journal record optionally referencing instruments or strategies."""

    model_config = ConfigDict(frozen=True)

    entry_id: UUID
    user_id: UUID
    instrument_id: UUID | None = None
    strategy_id: UUID | None = None
    portfolio_transaction_id: UUID | None = None
    thesis: str = Field(min_length=1)
    created_at: datetime
    is_private: bool = True


class JournalPort(Protocol):
    """Boundary port enforcing private-by-default access and export/delete controls."""

    def is_private_by_default(self) -> bool:
        """Confirm trade journal entries default to private user isolation."""
        ...
