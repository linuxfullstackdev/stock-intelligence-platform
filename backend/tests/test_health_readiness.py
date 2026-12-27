"""Tests for local dev config, /health/ready states, and secret hygiene (SIP-18 / B2)."""

import importlib
import pathlib
import unittest

from fastapi.testclient import TestClient
from pydantic import ValidationError as PydanticValidationError

from sip_platform.api.app import create_app
from sip_platform.core.config import Settings
from sip_platform.core.readiness import (
    DependencyCheckResult,
    DependencyState,
    ProbeCallable,
    evaluate_readiness,
)
from sip_platform.workers.celery_app import ping_worker

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


class TestHealthAndReadiness(unittest.TestCase):
    """Verify normal, degraded, unavailable, and credential-redacted readiness responses."""

    def test_unconfigured_readiness_returns_200_ok_for_stateless_tests(self) -> None:
        settings = Settings(database_url=None, redis_url=None, elasticsearch_url=None)
        client = TestClient(create_app(settings=settings))

        resp = client.get("/health/ready")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(len(body["checks"]), 3)
        self.assertTrue(all(item["status"] == "not_configured" for item in body["checks"]))
        self.assertTrue(body["checked_at_ist"].endswith("+05:30"))

    def test_all_dependencies_healthy_returns_200_ok(self) -> None:
        settings = Settings()

        def ok_probe(name: str, required: bool) -> ProbeCallable:
            return lambda _s: DependencyCheckResult(
                name=name,
                required=required,
                status=DependencyState.OK,
                detail=f"{name} healthy",
            )

        client = TestClient(
            create_app(
                settings=settings,
                readiness_evaluator=lambda s: evaluate_readiness(
                    s,
                    probes=(
                        ok_probe("postgres_timescaledb", True),
                        ok_probe("redis", True),
                        ok_probe("elasticsearch", False),
                    ),
                ),
            )
        )
        resp = client.get("/health/ready")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")

    def test_elasticsearch_outage_degrades_gracefully_with_200(self) -> None:
        settings = Settings(elasticsearch_url="http://127.0.0.1:9")

        def pg_ok(_s: Settings) -> DependencyCheckResult:
            return DependencyCheckResult(
                name="postgres_timescaledb",
                required=True,
                status=DependencyState.OK,
                detail="PostgreSQL 16 and TimescaleDB reachable",
            )

        def redis_ok(_s: Settings) -> DependencyCheckResult:
            return DependencyCheckResult(
                name="redis",
                required=True,
                status=DependencyState.OK,
                detail="Redis PING ok",
            )

        def es_down(_s: Settings) -> DependencyCheckResult:
            return DependencyCheckResult(
                name="elasticsearch",
                required=False,
                status=DependencyState.DEGRADED,
                detail="Elasticsearch unreachable; PostgreSQL fallback active",
            )

        client = TestClient(
            create_app(
                settings=settings,
                readiness_evaluator=lambda s: evaluate_readiness(
                    s, probes=(pg_ok, redis_ok, es_down)
                ),
            )
        )
        resp = client.get("/health/ready")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "degraded")

    def test_required_dependency_failure_returns_503_and_redacts_secrets(self) -> None:
        secret = "SUPER_SECRET_LOCAL_ONLY_TOKEN_123"
        settings = Settings(
            database_url=f"postgresql+psycopg://sip_user:{secret}@127.0.0.1:1/sip_dev",
            redis_url=f"redis://:{secret}@127.0.0.1:1/0",
            elasticsearch_url=None,
            readiness_timeout_seconds=0.5,
        )
        client = TestClient(create_app(settings=settings))
        resp = client.get("/health/ready")
        self.assertEqual(resp.status_code, 503)
        body = resp.json()
        self.assertEqual(body["status"], "unavailable")
        self.assertNotIn(secret, resp.text)

    def test_invalid_readiness_timeout_rejected_and_worker_ping(self) -> None:
        with self.assertRaises(PydanticValidationError):
            Settings(readiness_timeout_seconds=0.0)
        self.assertEqual(ping_worker(), "pong")


class TestLocalDevArtifacts(unittest.TestCase):
    """Validate B2 Compose, .env.example, TimescaleDB init, and local setup docs."""

    def test_compose_env_and_timescaledb_bootstrap_files(self) -> None:
        compose = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        env_example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
        init_sql = (REPO_ROOT / "infra/postgres/init/01-extensions.sql").read_text(encoding="utf-8")

        for service in (
            "postgres:",
            "redis:",
            "elasticsearch:",
            "backend:",
            "celery-worker:",
            "celery-beat:",
            "frontend:",
        ):
            self.assertIn(service, compose)

        # ADR-003 memory/eviction/Timescale safeguards
        self.assertIn("timescale/timescaledb:latest-pg16", compose)
        self.assertIn("noeviction", compose)
        self.assertIn("-Xms${ES_JVM_HEAP:-512m} -Xmx${ES_JVM_HEAP:-512m}", compose)
        self.assertIn("CREATE EXTENSION IF NOT EXISTS timescaledb;", init_sql)

        for key in (
            "SIP_DATABASE_URL=",
            "SIP_REDIS_URL=",
            "SIP_ELASTICSEARCH_URL=",
            "POSTGRES_PASSWORD=",
        ):
            self.assertIn(key, env_example)

        # Verify BYOK keys are blank placeholders in .env.example
        for secret_prefix in ("sk-", "AIza", "ghp_", "ATATT"):
            self.assertNotIn(secret_prefix, env_example)

    def test_backend_image_includes_alembic_and_celery_packaging(self) -> None:
        pyproject = (REPO_ROOT / "backend" / "pyproject.toml").read_text(encoding="utf-8")
        dockerfile = (REPO_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
        makefile = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")

        self.assertIn("packaging>=", pyproject)
        self.assertIn("alembic.ini", dockerfile)
        self.assertIn("COPY migrations /app/migrations", dockerfile)
        self.assertIn("migrate:", makefile)

        try:
            redis_transport = importlib.import_module("kombu.transport.redis")
        except ModuleNotFoundError as exc:
            if exc.name != "kombu":
                raise
        else:
            self.assertIsNotNone(redis_transport)


if __name__ == "__main__":
    unittest.main()
