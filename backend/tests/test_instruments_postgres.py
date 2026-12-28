"""PostgreSQL migration and constraint tests for the instrument master (SIP-21 / C1).

SQLite has no exclusion constraints, so these need a real server. Set SIP_TEST_POSTGRES_URL to
run them, as CI does. They create and drop their own temporary database and touch no other.
"""

import os
import unittest
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from sip_platform.domains.instruments.models import (
    InstrumentIsinModel,
    InstrumentListingModel,
    InstrumentModel,
    InstrumentNameModel,
)
from sip_platform.domains.instruments.reconciliation import reconcile_snapshot
from tests.instrument_fixtures import DAY_1, DAY_2, DAY_3, ISIN_A, ISIN_B, row, snapshot

_SERVER_URL = os.environ.get("SIP_TEST_POSTGRES_URL")
_MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
_TABLES = {
    "instruments",
    "instrument_isins",
    "instrument_names",
    "instrument_listings",
    "instrument_snapshots",
}
_STAMP = datetime(2026, 1, 5, 12, 30, tzinfo=UTC)


@unittest.skipUnless(_SERVER_URL, "SIP_TEST_POSTGRES_URL is not set")
class TestInstrumentMigrationOnPostgres(unittest.TestCase):
    """The migration must match the models and reject history that overlaps."""

    @classmethod
    def setUpClass(cls) -> None:
        assert _SERVER_URL is not None
        server = create_engine(_SERVER_URL, isolation_level="AUTOCOMMIT")
        cls.addClassCleanup(server.dispose)
        name = f"sip_test_{uuid4().hex}"
        with server.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{name}"'))
        cls.addClassCleanup(cls._drop_database, server, name)

        url = make_url(_SERVER_URL).set(database=name)
        cls.config = Config()
        cls.config.set_main_option("script_location", str(_MIGRATIONS))
        cls.config.set_main_option(
            "sqlalchemy.url", url.render_as_string(hide_password=False).replace("%", "%%")
        )
        command.upgrade(cls.config, "head")
        cls.engine = create_engine(url)
        cls.addClassCleanup(cls.engine.dispose)

    @staticmethod
    def _drop_database(server, name: str) -> None:  # type: ignore[no-untyped-def]
        with server.connect() as connection:
            connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))

    def setUp(self) -> None:
        self.session = Session(self.engine)
        self.addCleanup(self.session.close)  # Never committed, so each test starts empty.

    def _instrument(self) -> UUID:
        instrument = InstrumentModel(security_type="EQUITY", is_synthetic=True)
        self.session.add(instrument)
        self.session.flush()
        return instrument.instrument_id

    def _add(
        self,
        model: type[InstrumentIsinModel | InstrumentNameModel | InstrumentListingModel],
        instrument_id: UUID,
        valid_from: date,
        valid_to: date | None,
        **values: str,
    ) -> None:
        self.session.add(
            model(
                instrument_id=instrument_id,
                valid_from=valid_from,
                valid_to=valid_to,
                source_id="synthetic_dev_fixture",
                source_timestamp_utc=_STAMP,
                ingested_at_utc=_STAMP,
                **values,
            )
        )
        self.session.flush()

    def _assert_rejected(self, constraint: str, *args: object, **values: str) -> None:
        with self.assertRaises(IntegrityError) as caught, self.session.begin_nested():
            self._add(*args, **values)  # type: ignore[arg-type]
        self.assertIn(constraint, str(caught.exception))

    def test_models_match_migration_and_downgrade_is_clean(self) -> None:
        command.check(self.config)
        command.downgrade(self.config, "20261207_0001")
        self.assertFalse(_TABLES & set(inspect(self.engine).get_table_names()))
        command.upgrade(self.config, "head")
        self.assertLessEqual(_TABLES, set(inspect(self.engine).get_table_names()))

    def test_unknown_security_type_and_status_are_rejected(self) -> None:
        with self.assertRaises(IntegrityError) as caught, self.session.begin_nested():
            self.session.add(InstrumentModel(security_type="STOCK", is_synthetic=True))
            self.session.flush()
        self.assertIn("ck_instruments_security_type", str(caught.exception))
        self._assert_rejected(
            "ck_instrument_listings_status",
            InstrumentListingModel,
            self._instrument(),
            DAY_1,
            None,
            exchange="NSE",
            symbol="AAA",
            series="EQ",
            status="HALTED",
        )

    def test_reconciliations_run_one_at_a_time(self) -> None:
        reconcile_snapshot(self.session, snapshot(DAY_1, row("AAA", ISIN_A)))  # Still open.
        with Session(self.engine) as other:
            other.execute(text("SET LOCAL lock_timeout = '200ms'"))
            with self.assertRaises(OperationalError) as caught:
                reconcile_snapshot(other, snapshot(DAY_1, row("BBB", ISIN_B)))
        self.assertIn("lock timeout", str(caught.exception))

    def test_overlapping_names_are_rejected_and_adjacent_ones_allowed(self) -> None:
        one = self._instrument()
        self._add(InstrumentNameModel, one, DAY_1, DAY_3, name="Synthetic Old Ltd")
        self._assert_rejected(
            "ex_instrument_names_instrument", InstrumentNameModel, one, DAY_2, None, name="New"
        )
        self._add(InstrumentNameModel, one, DAY_3, None, name="Synthetic New Ltd")

    def test_overlapping_isins_are_rejected(self) -> None:
        one, two = self._instrument(), self._instrument()
        self._add(InstrumentIsinModel, one, DAY_1, DAY_3, isin=ISIN_A)
        self._assert_rejected(
            "ex_instrument_isins_instrument", InstrumentIsinModel, one, DAY_2, None, isin=ISIN_B
        )
        self._assert_rejected(
            "ex_instrument_isins_isin", InstrumentIsinModel, two, DAY_2, None, isin=ISIN_A
        )
        self._add(InstrumentIsinModel, two, DAY_3, None, isin=ISIN_A)

    def test_overlapping_listings_are_rejected_but_delisted_symbols_can_be_reused(self) -> None:
        one, two = self._instrument(), self._instrument()
        listing = {"exchange": "NSE", "series": "EQ", "status": "ACTIVE"}
        self._add(InstrumentListingModel, one, DAY_1, DAY_3, symbol="AAA", **listing)
        self._assert_rejected(
            "ex_instrument_listings_instrument",
            InstrumentListingModel,
            one,
            DAY_2,
            None,
            symbol="NEW",
            **listing,
        )
        self._assert_rejected(
            "ex_instrument_listings_symbol",
            InstrumentListingModel,
            two,
            DAY_2,
            None,
            symbol="AAA",
            **listing,
        )
        delisted = {**listing, "status": "DELISTED"}
        self._add(InstrumentListingModel, one, DAY_3, None, symbol="AAA", **delisted)
        self._add(InstrumentListingModel, two, DAY_3, None, symbol="AAA", **listing)


if __name__ == "__main__":
    unittest.main()
