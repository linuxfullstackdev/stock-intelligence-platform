"""Base class giving PostgreSQL tests a migrated temporary database.

Set SIP_TEST_POSTGRES_URL to run them, as CI does. Each class creates and drops its own
database and touches no other.
"""

import os
import unittest
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

_SERVER_URL = os.environ.get("SIP_TEST_POSTGRES_URL")
_MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


def _drop_database(server: Engine, name: str) -> None:
    with server.connect() as connection:
        connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))


@unittest.skipUnless(_SERVER_URL, "SIP_TEST_POSTGRES_URL is not set")
class PostgresTestCase(unittest.TestCase):
    """Migrate to head once per class; roll back after each test."""

    config: Config
    engine: Engine

    @classmethod
    def setUpClass(cls) -> None:
        assert _SERVER_URL is not None
        server = create_engine(_SERVER_URL, isolation_level="AUTOCOMMIT")
        cls.addClassCleanup(server.dispose)
        name = f"sip_test_{uuid4().hex}"
        with server.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{name}"'))
        cls.addClassCleanup(_drop_database, server, name)

        url = make_url(_SERVER_URL).set(database=name)
        cls.config = Config()
        cls.config.set_main_option("script_location", str(_MIGRATIONS))
        cls.config.set_main_option(
            "sqlalchemy.url", url.render_as_string(hide_password=False).replace("%", "%%")
        )
        command.upgrade(cls.config, "head")
        cls.engine = create_engine(url)
        cls.addClassCleanup(cls.engine.dispose)

    def setUp(self) -> None:
        self.session = Session(self.engine)
        self.addCleanup(self.session.close)  # Never committed, so each test starts clean.
