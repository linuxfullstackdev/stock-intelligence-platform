"""Celery application configuration for asynchronous ingestion and scheduled jobs."""

from typing import Any

from sip_platform.core.config import Settings, get_settings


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
    )

    def _ping() -> str:
        return "pong"

    worker_app.task(name="sip_platform.workers.ping")(_ping)

    return worker_app


def ping_worker() -> str:
    """Synchronous worker heartbeat helper for local diagnostics and tests."""
    return "pong"


celery_app = create_celery_app()
