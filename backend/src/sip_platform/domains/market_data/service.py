"""Market Data service: stored prices, shown only to users the source's licence allows."""

from uuid import UUID

from sqlalchemy.orm import Session

from sip_platform.domains._base import BaseDomainService
from sip_platform.domains.market_data.contracts import BarQuery, MarketBarContract
from sip_platform.domains.market_data.prices import read_bars


class MarketDataService(BaseDomainService):
    """Isolates provider adapters from normalized market series."""

    domain_key = "market_data"

    def get_bars(
        self, session: Session, query: BarQuery, *, source_id: str, viewer_user_id: UUID
    ) -> tuple[MarketBarContract, ...]:
        return read_bars(session, query, source_id=source_id, viewer_user_id=viewer_user_id)
