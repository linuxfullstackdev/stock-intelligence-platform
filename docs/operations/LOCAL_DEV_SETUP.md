# Local Development Environment Setup (`SIP-18` / `B2`)

This runbook documents the reproducible containerized development setup matching [ADR-002](../adr/ADR-002-modular-monolith-and-application-stack.md) and [ADR-003](../adr/ADR-003-storage-timeseries-jobs-search-and-vps-budget.md).

---

## 1. Prerequisites

- Docker Desktop / Docker Engine with Docker Compose v2+ (`docker compose version`)
- Free local ports: `5432` (PostgreSQL/TimescaleDB), `6379` (Redis), `9200` (Elasticsearch), `8000` (FastAPI), `5173` (Vite React SPA)
- At least `6–8 GB` available RAM for the full 7-container stack (per [ADR-003](../adr/ADR-003-storage-timeseries-jobs-search-and-vps-budget.md) memory bounds)

---

## 2. First-Time Setup (`make up`)

From the repository root:

```bash
# 1. Create your local .env from .env.example (never commit .env)
make env

# 2. Validate Docker Compose configuration syntax
make compose-config

# 3. Build and start Postgres+TimescaleDB, Redis, Elasticsearch, FastAPI, Celery worker/beat, and Vite frontend
make up

# 4. Once postgres and backend are running (check `make ps`), apply database migrations
make migrate
```

What starts inside `docker-compose.yml`:
- `postgres` (`timescale/timescaledb:latest-pg16`, `2048m` cap) — bootstraps `timescaledb` automatically via [01-extensions.sql](../../infra/postgres/init/01-extensions.sql)
- `redis` (`redis:7-alpine`, `256m` cap, `--maxmemory-policy noeviction` for Celery broker reliability)
- `elasticsearch` (`8.17.0` single-node, `1024m` cap, `-Xms512m -Xmx512m` JVM heap)
- `backend` (`FastAPI` on `:8000`, `/health` and `/health/ready`)
- `celery-worker` (`--concurrency=2`) and `celery-beat`
- `celery-ingestion` (one process, `512m` cap): security list and price downloads, off until `SIP_PRICE_INGESTION_ENABLED=true`
- `frontend` (`Vite` SPA on `:5173` proxying `/api` and `/health` to `http://backend:8000`)

---

## 3. Verifying Health & Extensions

```bash
# Check container statuses
make ps

# Check backend liveness & readiness (PostgreSQL/TimescaleDB, Redis, Elasticsearch)
make health
```

Expected behavior:
- `GET http://localhost:8000/health` → `200 OK` (`status: "ok"`, `display_timezone: "Asia/Kolkata"`, `domain_count: 12`)
- `GET http://localhost:8000/health/ready` → `200 OK` (`status: "ok"` when all services are up; `200` `status: "degraded"` if Elasticsearch alone is stopped/booting so LMS falls back cleanly to PostgreSQL; `503` `status: "unavailable"` if PostgreSQL/TimescaleDB or Redis is unreachable)
- Frontend UI shell → open `http://localhost:5173`

To verify the `timescaledb` extension inside Postgres manually:

```bash
docker compose exec postgres psql -U sip_user -d sip_dev -c "SELECT extname, extversion FROM pg_extension WHERE extname = 'timescaledb';"
```

---

## 4. Running Host Tests Without Docker

Backend unit/boundary/readiness tests run offline on the host (`Python 3.12+`):

```bash
make test-backend
```

For native frontend development on host (`Node 22+`), see [frontend/README.md](../../frontend/README.md).

---

## 5. Troubleshooting Port Conflicts

If another local service already uses PostgreSQL port `5432` or Elasticsearch port `9200` on your laptop, override only the host-mapped ports in your gitignored `.env` (containers inside Compose continue talking over `postgres:5432` and `elasticsearch:9200`):

```dotenv
POSTGRES_PORT=5433
ES_PORT=9201
```

Then run `make up` and `make migrate` again.
