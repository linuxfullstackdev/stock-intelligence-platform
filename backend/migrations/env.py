"""Alembic migration environment configured from SIP_DATABASE_URL."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool

from sip_platform.core.config import get_settings
from sip_platform.core.database import Base, create_db_engine
from sip_platform.domains.accounts_ops import models as _accounts_models  # noqa: F401
from sip_platform.domains.instruments import models as _instrument_models  # noqa: F401
from sip_platform.domains.market_data import models as _market_data_models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _database_url() -> str:
    configured = config.get_main_option("sqlalchemy.url")
    if configured:
        return configured
    env_url = get_settings().database_url
    if env_url:
        return env_url
    raise RuntimeError("SIP_DATABASE_URL must be set before running Alembic migrations.")


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = create_db_engine(_database_url())
    if connectable.url.get_backend_name() != "sqlite":
        pool.NullPool  # keep explicit runtime pool handling via engine
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
