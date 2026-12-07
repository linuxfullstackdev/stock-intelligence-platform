"""Trading Lab & backtesting public contracts (Phase 7 I1–I4, anti-look-ahead)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class StrategyVersionContract(BaseModel):
    """Immutable versioned strategy specification (REQ-038, I1)."""

    model_config = ConfigDict(frozen=True)

    strategy_id: UUID
    version: int = Field(ge=1)
    timeframe: str = Field(pattern="^(15m|1d)$")
    initial_capital_inr: Decimal


class BacktestRunContract(BaseModel):
    """Immutable backtest metadata enforcing point-in-time reproducibility (REQ-092)."""

    model_config = ConfigDict(frozen=True)

    run_id: UUID
    strategy_version: StrategyVersionContract
    dataset_as_of_start: date
    dataset_as_of_end: date
    engine_version: str = Field(min_length=1)
    executed_at: datetime
    anti_lookahead_enforced: bool = True


class TradingLabPort(Protocol):
    """Boundary port for reproducible, bias-checked strategy backtesting."""

    def supports_point_in_time(self) -> bool:
        """Confirm backtest engine enforces point-in-time leakage prevention."""
        ...
