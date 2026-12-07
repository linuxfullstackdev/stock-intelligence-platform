"""UTC storage and IST (Asia/Kolkata) display timezone helpers (ADR-004, REQ-102)."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sip_platform.core.exceptions import ValidationError

UTC_ZONE = UTC
IST_ZONE = ZoneInfo("Asia/Kolkata")


def _require_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValidationError(
            "Naive datetime is forbidden; supply an explicit timezone-aware datetime."
        )
    return dt


def ensure_utc(dt: datetime) -> datetime:
    """Normalize a timezone-aware datetime to UTC for persistent storage."""
    return _require_aware(dt).astimezone(UTC_ZONE)


def to_ist(dt: datetime) -> datetime:
    """Convert a timezone-aware datetime to Asia/Kolkata (IST) for market-session display."""
    return _require_aware(dt).astimezone(IST_ZONE)


def format_ist_iso(dt: datetime) -> str:
    """Render a timezone-aware datetime as an ISO-8601 string in IST (+05:30)."""
    return to_ist(dt).isoformat()
