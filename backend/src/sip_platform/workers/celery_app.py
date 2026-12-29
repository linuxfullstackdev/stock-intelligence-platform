"""Celery application configuration for asynchronous ingestion and scheduled jobs."""

from typing import Any

from sip_platform.core.config import Settings, get_settings

INGESTION_QUEUE = "ingestion"
PRICE_TASK = "sip_platform.workers.ingest_prices"
PRICE_INTERVAL_SECONDS = 30 * 60
LATEST_TASK = "sip_platform.workers.refresh_latest_prices"
LATEST_INTERVAL_SECONDS = 5 * 60
QUALITY_TASK = "sip_platform.workers.check_data_quality"
AUDIT_TASK = "sip_platform.workers.delete_old_audit_events"
AUDIT_INTERVAL_SECONDS = 60 * 60


def create_celery_app(settings: Settings | None = None) -> Any:
    """Build Celery app when celery is installed; safe import in lightweight unit environments."""
    resolved = settings or get_settings()
    try:
        from celery import Celery
    except ImportError:
        return None

    broker = resolved.celery_broker_url or resolved.redis_url or "memory://"
    backend = resolved.celery_result_backend or resolved.redis_url or "cache+memory://"
    worker_app = Celery("sip_platform", broker=broker, backend=backend)
    worker_app.conf.update(
        enable_utc=True,
        timezone=resolved.display_timezone,
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        task_acks_late=True,
        worker_prefetch_multiplier=1,
        # Its own queue, read by one single-process worker, so provider limits hold.
        task_routes={
            PRICE_TASK: {"queue": INGESTION_QUEUE},
            LATEST_TASK: {"queue": INGESTION_QUEUE},
        },
        beat_schedule={
            "ingest-prices": {
                "task": PRICE_TASK,
                "schedule": PRICE_INTERVAL_SECONDS,
                # Missed runs must not pile up: each run already catches up on its own.
                "options": {"expires": PRICE_INTERVAL_SECONDS},
            },
            # A check, not a download: prices are fetched once per quarter hour in market hours.
            "refresh-latest-prices": {
                "task": LATEST_TASK,
                "schedule": LATEST_INTERVAL_SECONDS,
                "options": {"expires": LATEST_INTERVAL_SECONDS},
            },
            "delete-old-audit-events": {
                "task": AUDIT_TASK,
                "schedule": AUDIT_INTERVAL_SECONDS,
                "options": {"expires": AUDIT_INTERVAL_SECONDS},
            },
            # Only database work, so the general worker runs it. It reports once a day.
            "check-data-quality": {
                "task": QUALITY_TASK,
                "schedule": PRICE_INTERVAL_SECONDS,
                "options": {"expires": PRICE_INTERVAL_SECONDS},
            },
        },
    )

    def _ping() -> str:
        return "pong"

    worker_app.task(name="sip_platform.workers.ping")(_ping)

    def _ingest_prices() -> dict[str, object]:
        from sip_platform.workers.price_ingestion import ingest_prices_once

        return ingest_prices_once(resolved)

    worker_app.task(name=PRICE_TASK)(_ingest_prices)

    def _refresh_latest_prices() -> str:
        from sip_platform.workers.price_ingestion import refresh_latest_once

        return refresh_latest_once(resolved)

    worker_app.task(name=LATEST_TASK)(_refresh_latest_prices)

    def _check_data_quality() -> str:
        from sip_platform.workers.price_ingestion import check_quality_once

        return check_quality_once(resolved)

    worker_app.task(name=QUALITY_TASK)(_check_data_quality)

    def _delete_old_audit_events() -> int:
        from sip_platform.workers.audit_cleanup import delete_old_audit_events_once

        return delete_old_audit_events_once(resolved)

    worker_app.task(name=AUDIT_TASK)(_delete_old_audit_events)

    return worker_app


def ping_worker() -> str:
    """Synchronous worker heartbeat helper for local diagnostics and tests."""
    return "pong"


celery_app = create_celery_app()
