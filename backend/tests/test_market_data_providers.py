"""Tests for opening provider connections (SIP-22 / C2). Nothing calls the network."""

import unittest
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID

import httpx
from pydantic import SecretStr

from sip_platform.core.config import Settings
from sip_platform.domains.market_data import providers
from sip_platform.domains.market_data.contracts import BarRequest
from sip_platform.domains.market_data.errors import ProviderError, SourceNotApprovedError
from sip_platform.domains.market_data.models import DataSourceModel
from sip_platform.domains.market_data.registry import SourceRegistryService
from tests.instrument_fixtures import build_session_factory
from tests.source_fixtures import UNKNOWN_USER, source_row

_APPROVED = {
    "approval_status": "APPROVED",
    "terms_checked_on": date(2026, 1, 5),
    "approved_at_utc": datetime(2026, 1, 5, tzinfo=UTC),
    "approved_by_user_id": UNKNOWN_USER,
}
_REQUEST = BarRequest(
    instrument_id=UUID("00000000-0000-0000-0000-000000000001"),
    isin="INE000A01004",
    timeframe="1d",
    from_date=date(2010, 1, 4),
    to_date=date(2026, 1, 8),  # Two requests: more than one 3,650-day piece.
)


class TestOpenUpstox(unittest.TestCase):
    """The gate must hold when opening a connection and for as long as it is used."""

    def setUp(self) -> None:
        providers._limiters.clear()
        self.addCleanup(providers._limiters.clear)
        self.factory = build_session_factory()
        self.calls = 0
        self.revoke_during_call = False

    def _add(self, source_id: str, **overrides: object) -> None:
        with self.factory() as session:
            session.add(source_row(source_id, **overrides))
            session.commit()

    def _handle(self, _request: httpx.Request) -> httpx.Response:
        self.calls += 1
        if self.revoke_during_call:
            with self.factory() as session:
                SourceRegistryService().revoke(session, "upstox_eod")
        return httpx.Response(200, json={"status": "success", "data": {"candles": []}})

    def _open(self, source_id: str = "upstox_eod", token: str | None = "synthetic-token"):  # type: ignore[no-untyped-def]
        settings = Settings(
            environment="test",
            upstox_analytics_token=SecretStr(token) if token is not None else None,
        )
        client = httpx.Client(transport=httpx.MockTransport(self._handle))
        return providers.open_upstox(self.factory, source_id, settings, client)

    def test_approved_source_and_token_open_a_working_adapter(self) -> None:
        self._add("upstox_eod", **_APPROVED)
        self.assertEqual(self._open().fetch_bars(_REQUEST), ())
        self.assertEqual(self.calls, 2)

    def test_pending_source_or_missing_token_cannot_open(self) -> None:
        self._add("upstox_eod")
        with self.assertRaises(SourceNotApprovedError):
            self._open()
        self._add("upstox_15m", freshness_tier="DELAYED_15M", **_APPROVED)
        for token in (None, "", " "):
            with self.assertRaises(ProviderError):
                self._open("upstox_15m", token)

    def test_revocation_stops_an_adapter_already_open(self) -> None:
        self._add("upstox_eod", **_APPROVED)
        adapter = self._open()
        with self.factory() as session:
            SourceRegistryService().revoke(session, "upstox_eod")
        with self.assertRaises(SourceNotApprovedError):
            adapter.fetch_bars(_REQUEST)
        self.assertEqual(self.calls, 0)

    def test_revocation_stops_a_fetch_between_requests(self) -> None:
        self._add("upstox_eod", **_APPROVED)
        adapter = self._open()
        self.revoke_during_call = True
        with self.assertRaises(SourceNotApprovedError):
            adapter.fetch_bars(_REQUEST)
        self.assertEqual(self.calls, 1)

    def test_feeds_of_one_provider_share_the_limiter(self) -> None:
        self._add("upstox_eod", **_APPROVED)
        self._add("upstox_15m", freshness_tier="DELAYED_15M", **_APPROVED)
        self.assertIs(self._open()._limiter, self._open("upstox_15m")._limiter)

    def test_missing_or_changed_limits_are_refused(self) -> None:
        self._add("upstox_eod", **_APPROVED)
        self._open()
        for limits in ([], [{"max_requests": 999, "per_seconds": 1}]):
            with self.factory() as session:
                session.get_one(DataSourceModel, "upstox_eod").rate_limits = limits
                session.commit()
            with self.assertRaises(ProviderError):
                self._open()


class TestSingleEntryPoint(unittest.TestCase):
    """Only providers.py may build the adapter, because that is where approval is enforced."""

    def test_nothing_else_uses_the_upstox_adapter(self) -> None:
        source_root = Path(providers.__file__).parents[2]
        users = {
            str(path.relative_to(source_root))
            for path in source_root.rglob("*.py")
            if path.name not in ("upstox.py", "upstox_quotes.py", "upstox_corporate_actions.py")
            and any(
                name in path.read_text(encoding="utf-8")
                for name in (
                    "adapters.upstox",
                    "UpstoxHistoricalAdapter",
                    "UpstoxQuotesAdapter",
                    "UpstoxCorporateActionsAdapter",
                    "UpstoxClient",
                    "import upstox",
                )
            )
        }
        self.assertEqual(users, {"domains/market_data/providers.py"})


if __name__ == "__main__":
    unittest.main()
