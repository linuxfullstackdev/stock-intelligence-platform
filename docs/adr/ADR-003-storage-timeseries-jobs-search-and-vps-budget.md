# ADR-003: Storage, TimescaleDB, Celery/Redis, Elasticsearch & VPS Budget

- **Status:** Proposed for Owner Approval (`2026-12-03` alignment review input; pending [SIP-15](https://linuxfullstackdev.atlassian.net/browse/SIP-15) PR acceptance)
- **Date:** 2026-12-03
- **Addresses:** [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md) `#5`, `#7`, `#12`; [REQUIREMENTS_MATRIX.md](../planning/REQUIREMENTS_MATRIX.md) `REQ-067`, `REQ-076`, `REQ-077`, `REQ-084`, `REQ-096`
- **Gates Tasks:** `B1`, `B2`, `C3`, `E2`, `K3`, `M1`, `M2`, `M4`

---

## 1. Context

Two decisions from the `2026-12-03` alignment review strongly constrain infrastructure design:
1. **Service stack from Phase 1:** `PostgreSQL 16` + **`TimescaleDB`** extension + **`Celery` / `Redis`** + **`Elasticsearch`** running together in Docker Compose from Phase 1 (`B2`), rather than deferring TimescaleDB or Elasticsearch until later phases.
2. **Hosting budget ceiling (`OPEN_DECISIONS` #12):** Local Docker for dev/personal runs plus a **low-cost single-VPS deployment option (`~$20–$40/mo`)** (typically `4 vCPU / 8 GB RAM`, or `4 GB RAM` entry tier, with SSD storage).
3. **Quantitative SLOs (`REQ-077`):** Screener `p95 <= 500 ms` (`5 s` hard query timeout), API `p95 <= 300 ms`, daily backups (`RPO <= 24 h`, `RTO <= 2 h`).

Running Elasticsearch + TimescaleDB + Celery + FastAPI inside a `$20–$40/mo` VPS will cause Out-Of-Memory (`OOM`) crashes unless explicit memory caps, index/chunk strategies, and outage fallbacks are standardized upfront.

---

## 2. Decision

1. **Relational & Time-Series Storage (`REQ-084`):** Use **`PostgreSQL 16` + `TimescaleDB`** (`timescaledb` official image) as the unified transactional and time-series database:
   - Use standard relational tables for `instruments`, `financial_statements`, `formula_definitions`, `screener` configs, `portfolio` ledgers, `academy`, `journal`, and `source_registry`.
   - Store `price_bars_eod` (`10+ years` ≈ ~5–12M rows across NSE equities/indices/delisted) and `price_bars_intraday_15m` (`1–2 years` ≈ ~15–25M rows) as **TimescaleDB hypertables** partitioned on `(trade_timestamp_utc / trade_date_ist)` (`chunk_time_interval`: `1 year` for EOD, `1 month` for 15-min intraday).
   - Enable native TimescaleDB compression on chunks older than `90 days` (`segmentby = instrument_id, source_id, freshness_tier`, `orderby = observed_at DESC`) and store monetary values using exact `NUMERIC`/`DECIMAL` (`precision/scale` appropriate to asset/currency, never `FLOAT8` for money or ratios).
   - Pre-compute latest snapshot / screener read views (`derived_screener_snapshot` indexed materialized/incremental tables updated by ingestion/formula pipelines) so Screener `E2` evaluates within **`p95 <= 500 ms`** and **`5 s` hard `statement_timeout`** without scanning raw multi-year tick/bar hypertables per request.
2. **Background Jobs & Cache:** Use **`Redis 7`** + **`Celery`** (worker + Celery Beat scheduler) for idempotent provider ingestion, delayed intraday polling during NSE hours (`IST`), corporate-action recomputations, derived fundamental/technical calculations, screen-alert evaluation, and backup/housekeeping jobs.
   - Enforce idempotency keys, exponential backoff retries, structured failure logs, and dead-letter visibility (`C3`, `M1`).
3. **Full-Text Search & Graceful Fallback (`REQ-096`):** Run single-node **`Elasticsearch 8.x`** always-on in Docker Compose (`B2`), capped strictly for single-VPS footprint, powering Academy (`K3`) full-text search with filters and relevance tuning.
   - **Mandatory degradation rule:** If Elasticsearch is unreachable or degraded, LMS navigation and lesson search must **never return 500**; APIs automatically fall back to PostgreSQL `tsvector` / keyword-tag filtering and surface a non-blocking degraded-search notice (`K3`).
4. **Deployment & Single-VPS Resource Budget (`~$20–$40/mo`, `8 GB RAM` target VPS / `4 GB` tight floor):**
   Configure explicit container `mem_limit` and runtime bounds in `B2` Docker Compose templates:
   - `postgres/timescaledb`: `2.0–2.5 GB` limit (`shared_buffers=512MB–1GB`, `work_mem=16MB`)
   - `elasticsearch`: `-Xms512m -Xmx512m` JVM heap, `discovery.type=single-node`, `xpack.security.enabled=false` on private Docker bridge network, `mem_limit: 1024m`
   - `fastapi` (`uvicorn`/`gunicorn` workers): `512m–768m`
   - `celery` worker (`--concurrency=2` on VPS) + `celery-beat`: `768m–1024m`
   - `redis`: `256m` (`maxmemory 200mb`, `allkeys-lru` for cache DB; persistent `appendonly` queue DB or separate Redis DB/instance policy documented in `B2`)
   - `caddy` / `nginx` serving static `React + Vite` SPA & TLS: `128m`
   - Remaining OS headroom (`~1.5–2.5 GB`) protects against OOM kills during `pg_dump` or heavy backtests.
5. **Backups, DR & SLO Targets (`REQ-077`):**
   - Automated daily encrypted PostgreSQL + TimescaleDB backup (`pg_dump` / compressed snapshot to local off-host object storage/S3-compatible bucket) + weekly restore verification drill (`M4`).
   - Targets: **Screener API `p95 <= 500 ms`** (`5 s` hard SQL `statement_timeout`), **Standard CRUD/Detail API `p95 <= 300 ms`**, **Backup `RPO <= 24 h`**, **`RTO <= 2 h`**.

---

## 3. Options Considered

| Choice | Alternative Not Chosen | Reason for Selected Decision |
|---|---|---|
| Time-series | Plain Postgres range partitioning or external ClickHouse | Owner approved `TimescaleDB` from Phase 1. Timescale keeps full ACID joins against `instruments` and `corporate_actions`, avoids maintaining a second OLAP cluster (`ClickHouse`), and adds automatic chunk compression for `15-min` intraday depth (`1–2 yrs`) + `10+ yrs` EOD. |
| Job queue | Postgres `SKIP LOCKED` queue or `ARQ` | Owner selected `Celery + Redis` to get mature scheduled cron (`Celery Beat`), retry/dead-letter routing, and worker concurrency control across periodic EOD, delayed intraday, fundamental recalculation, and LMS re-indexing tasks. |
| Search activation | Docker profile-gated ES (deferred until Phase 9) | Owner chose always-on ES in Docker from Phase 1 (`B2`) so `B2` dev/CI parity matches final topology; explicit `-Xmx512m` heap capping makes always-on ES feasible within `$20–$40/mo` (`8 GB` VPS) and keeps PostgreSQL fallback mandatory. |

---

## 4. Consequences, Costs & Risks

- **RAM Pressure on Minimum VPS Tiers:** An `8 GB RAM` VPS (`~$24–$40/mo`) comfortably fits this exact container budget; a smaller `4 GB RAM` VPS leaves very tight headroom while `Elasticsearch` (`1 GB`), `TimescaleDB` (`1.5–2 GB`), and `Celery` run concurrently. Document `8 GB RAM` as recommended VPS baseline (with explicit `--profile` / reduced concurrency notes for `4 GB` test hosts).
- **Redis Queue Persistence vs Cache Eviction:** Never mix Celery broker keys with `allkeys-lru` cache eviction in the same Redis `maxmemory-policy` (`noeviction` is required for Celery broker reliability, or run cache vs broker with distinct eviction safeguards in `B2`).
- **Reversibility:** High for compute (`Celery`/`FastAPI`), medium for `TimescaleDB` (standard SQL hypertables remain migratable back to native PostgreSQL 16 declarative partitioning if ever needed).
