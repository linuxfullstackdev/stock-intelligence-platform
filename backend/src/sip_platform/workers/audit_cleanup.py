"""Worker entry point that deletes security-log entries past their retention (B5)."""

from datetime import UTC, datetime

from sip_platform.core.config import Settings
from sip_platform.core.database import create_session_factory
from sip_platform.domains.accounts_ops.audit import delete_expired


def delete_old_audit_events_once(settings: Settings) -> int:
    """Delete expired entries and return how many there were."""
    if not settings.database_url:
        raise RuntimeError("SIP_DATABASE_URL is not set.")
    factory = create_session_factory(settings.database_url)
    try:
        with factory() as session:
            return delete_expired(session, datetime.now(tz=UTC))
    finally:
        factory.kw["bind"].dispose()
