"""Dependency readiness checks for PostgreSQL/TimescaleDB, Redis, and Elasticsearch (B2 / ADR-003)."""

from collections.abc import Callable
from datetime import UTC, datetime
from enum import StrEnum

import httpx
from pydantic import BaseModel, ConfigDict

from sip_platform.core.config import Settings
from sip_platform.shared_finance.timezones import format_ist_iso


class DependencyState(StrEnum):
    """Per-dependency and aggregate service readiness states."""

    OK = "ok"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"
    NOT_CONFIGURED = "not_configured"


class DependencyCheckResult(BaseModel):
    """Sanitized dependency health check result (never exposes credentials or full URIs)."""

    model_config = ConfigDict(frozen=True)

    name: str
    required: bool
    status: DependencyState
    detail: str


class ReadinessReport(BaseModel):
    """Aggregate readiness payload returned by `/health/ready`."""

    model_config = ConfigDict(frozen=True)

    status: DependencyState
    checked_at_ist: str
    checks: tuple[DependencyCheckResult, ...]


ProbeCallable = Callable[[Settings], DependencyCheckResult]


def _probe_postgres(settings: Settings) -> DependencyCheckResult:
    if not settings.database_url:
        return DependencyCheckResult(
            name="postgres_timescaledb",
            required=True,
            status=DependencyState.NOT_CONFIGURED,
            detail="SIP_DATABASE_URL not configured",
        )
    try:
        import psycopg  # local import keeps unit tests independent of C driver load
    except ImportError:
        return DependencyCheckResult(
            name="postgres_timescaledb",
            required=True,
            status=DependencyState.UNAVAILABLE,
            detail="psycopg driver not installed",
        )

    conninfo = settings.database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    timeout = max(1, int(round(settings.readiness_timeout_seconds)))
    try:
        with psycopg.connect(conninfo, connect_timeout=timeout) as conn, conn.cursor() as cur:
            cur.execute("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb');")
            row = cur.fetchone()
            has_timescale = bool(row and row[0])
        if not has_timescale:
            return DependencyCheckResult(
                name="postgres_timescaledb",
                required=True,
                status=DependencyState.UNAVAILABLE,
                detail="PostgreSQL reachable but timescaledb extension missing",
            )
        return DependencyCheckResult(
            name="postgres_timescaledb",
            required=True,
            status=DependencyState.OK,
            detail="PostgreSQL 16 and TimescaleDB reachable",
        )
    except Exception as exc:  # noqa: BLE001 — return sanitized error class name only
        return DependencyCheckResult(
            name="postgres_timescaledb",
            required=True,
            status=DependencyState.UNAVAILABLE,
            detail=f"Database probe failed ({type(exc).__name__})",
        )


def _probe_redis(settings: Settings) -> DependencyCheckResult:
    if not settings.redis_url:
        return DependencyCheckResult(
            name="redis",
            required=True,
            status=DependencyState.NOT_CONFIGURED,
            detail="SIP_REDIS_URL not configured",
        )
    try:
        import redis
    except ImportError:
        return DependencyCheckResult(
            name="redis",
            required=True,
            status=DependencyState.UNAVAILABLE,
            detail="redis client not installed",
        )

    try:
        client = redis.from_url(
            settings.redis_url,
            socket_connect_timeout=settings.readiness_timeout_seconds,
            socket_timeout=settings.readiness_timeout_seconds,
        )
        try:
            ok = bool(client.ping())
        finally:
            client.close()
        return DependencyCheckResult(
            name="redis",
            required=True,
            status=DependencyState.OK if ok else DependencyState.UNAVAILABLE,
            detail="Redis PING ok" if ok else "Redis PING returned false",
        )
    except Exception as exc:  # noqa: BLE001 — return sanitized error class name only
        return DependencyCheckResult(
            name="redis",
            required=True,
            status=DependencyState.UNAVAILABLE,
            detail=f"Redis probe failed ({type(exc).__name__})",
        )


def _probe_elasticsearch(settings: Settings) -> DependencyCheckResult:
    if not settings.elasticsearch_url:
        return DependencyCheckResult(
            name="elasticsearch",
            required=False,
            status=DependencyState.NOT_CONFIGURED,
            detail="SIP_ELASTICSEARCH_URL not configured",
        )
    url = f"{settings.elasticsearch_url.rstrip('/')}/_cluster/health"
    try:
        response = httpx.get(url, timeout=settings.readiness_timeout_seconds)
        if response.status_code != 200:
            return DependencyCheckResult(
                name="elasticsearch",
                required=False,
                status=DependencyState.DEGRADED,
                detail=f"Elasticsearch HTTP {response.status_code}; PostgreSQL fallback active",
            )
        cluster_status = response.json().get("status", "unknown")
        if cluster_status in {"green", "yellow"}:
            return DependencyCheckResult(
                name="elasticsearch",
                required=False,
                status=DependencyState.OK,
                detail=f"Elasticsearch cluster status={cluster_status}",
            )
        return DependencyCheckResult(
            name="elasticsearch",
            required=False,
            status=DependencyState.DEGRADED,
            detail=f"Elasticsearch cluster status={cluster_status}; PostgreSQL fallback active",
        )
    except Exception as exc:  # noqa: BLE001 — ES outage degrades gracefully per ADR-003
        return DependencyCheckResult(
            name="elasticsearch",
            required=False,
            status=DependencyState.DEGRADED,
            detail=f"Elasticsearch unreachable ({type(exc).__name__}); PostgreSQL fallback active",
        )


DEFAULT_READINESS_PROBES: tuple[ProbeCallable, ...] = (
    _probe_postgres,
    _probe_redis,
    _probe_elasticsearch,
)


def evaluate_readiness(
    settings: Settings,
    probes: tuple[ProbeCallable, ...] = DEFAULT_READINESS_PROBES,
) -> ReadinessReport:
    """Run readiness probes and compute aggregate status without leaking secrets."""
    results = tuple(probe(settings) for probe in probes)

    if any(r.required and r.status == DependencyState.UNAVAILABLE for r in results):
        aggregate = DependencyState.UNAVAILABLE
    elif any(r.status in {DependencyState.DEGRADED, DependencyState.UNAVAILABLE} for r in results):
        aggregate = DependencyState.DEGRADED
    else:
        aggregate = DependencyState.OK

    return ReadinessReport(
        status=aggregate,
        checked_at_ist=format_ist_iso(datetime.now(tz=UTC)),
        checks=results,
    )
