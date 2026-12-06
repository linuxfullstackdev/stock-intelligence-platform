# ADR-002: Modular Monolith Boundaries, Application Stack & Charting

- **Status:** Proposed for Owner Approval (`2026-12-03` alignment review input; pending [SIP-15](https://linuxfullstackdev.atlassian.net/browse/SIP-15) PR acceptance)
- **Date:** 2026-12-03
- **Addresses:** [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md) `#5`, `#8`; [REQUIREMENTS_MATRIX.md](../planning/REQUIREMENTS_MATRIX.md) `REQ-030`, `REQ-076`, `REQ-082`, `REQ-083`
- **Gates Tasks:** `B1`–`B4`, `E3`, `F1`, `F3`, `G3`, `H3`

---

## 1. Context

The platform spans 11 phases and 12 logical domains (from ingestion and deterministic decimal math to screeners, portfolio ledgers, backtesting, AI research, LMS, and journaling) while targeting a solo-owner development model and a `~$20–$40/mo` VPS ceiling ([ADR-003](ADR-003-storage-timeseries-jobs-search-and-vps-budget.md)). We must choose:
1. Service topology (`Modular Monolith` vs microservices).
2. Backend language/framework and API contract approach.
3. Frontend architecture.
4. Financial & analytical charting libraries compatible with Apache/MIT/OSS licensing (supporting future SaaS without surprise commercial license fees).

---

## 2. Decision

1. **Architecture Style — Modular Monolith (`REQ-082`, `REQ-083`):** Build a single deployable backend modular monolith with strict internal Python package boundaries and explicit data-layer separation:
   - Domain modules: `accounts_ops`, `instruments`, `market_data`, `fundamentals`, `technicals`, `screener`, `mutual_funds`, `portfolio`, `trading_lab`, `ai_research`, `academy`, `journal`, plus `shared_finance` (pure `Decimal` arithmetic, `IST` time utilities, null/provenance types).
   - **Dependency rules:**
     - Provider adapters (`market_data.adapters.*`, `ai_research.adapters.*`) sit at the edge behind typed Protocol interfaces and never leak raw vendor JSON schemas into domain calculators or UI responses.
     - Persist 5 distinct conceptual layers: `master/reference` → `raw provider payloads` (immutable/idempotent) → `normalized series/statements` → `derived metrics/indicators` → `user-owned records`.
     - Cross-module calls occur through explicit module service interfaces rather than ad-hoc cross-module ORM joins across unrelated tables.
2. **Backend Stack:** **`Python 3.12+`**, **`FastAPI`**, **`SQLAlchemy 2.0`**, **`Alembic`**, and **`Pydantic v2`** (with strict `Decimal` serialization and OpenAPI 3.1 schema export).
   - Contract sync: Generate TypeScript API client types from FastAPI's OpenAPI spec (`openapi-typescript`) in CI (`B3`) so frontend/backend schemas never drift.
3. **Frontend Stack:** **`React` + `Vite` + `TypeScript` SPA**, styled with **`Tailwind CSS` + `shadcn/ui`** primitives, using **`TanStack Router`**, **`TanStack Query`**, and **`TanStack Table`** (virtualized sortable/filterable screener & portfolio tables).
4. **Charting Libraries (`OPEN_DECISIONS` #8):**
   - **`TradingView Lightweight Charts` (Apache 2.0)** for interactive OHLCV price charts, candlesticks, volume histograms, and technical indicator overlays/panes (`F3`).
   - **`Recharts` or `Apache ECharts` (MIT / Apache 2.0)** for multi-period fundamental bar/line trends, portfolio allocation/XIRR equity curves, drawdown visuals, and Trading Lab walk-forward plots.
   - Do **not** depend on proprietary commercial chart packages (`Highcharts Stock`, `TradingView Advanced Charts` proprietary bundle).

---

## 3. Options Considered

| Component | Alternative Considered | Trade-Off & Decision Rationale |
|---|---|---|
| Topology | Microservices / separate domain services | Premature network boundaries multiply deployment, distributed tracing, and VPS memory overhead without independent scaling bottlenecks. Modular monolith obeys `AGENTS.md` ("avoid microservices without measured need"). |
| Backend | `Django 5 + DRF` or `Django Ninja` | Django Admin speeds up quick CRUD/CMS screens, but FastAPI + SQLAlchemy 2.0 + Pydantic v2 gives cleaner async HTTP execution (helpful for concurrent delayed feeds & AI calls), lighter VPS memory footprint, explicit non-ORM domain layers for pure `Decimal` math, and zero-boilerplate OpenAPI-to-TS typing. Custom internal Admin views (`M1`, `K1`) are already scoped in React. |
| Frontend | `Next.js` (App Router) | Next.js requires maintaining a stateful Node SSR runtime inside the `$20–$40/mo` VPS alongside Postgres/Timescale, Redis, Celery, and Elasticsearch. A static `React + Vite` SPA served by Nginx/Caddy costs ~0 Node runtime RAM, excels at client-heavy tables/charts, and uses generated FastAPI OpenAPI types cleanly. |
| Charting | `TradingView Advanced Charts` / `Highcharts Stock` | Both impose commercial/registration restrictions for future multi-user SaaS (`#11`, `#8`). `Lightweight Charts` (Apache 2.0) + `ECharts`/`Recharts` are permissively licensed and satisfy all candlestick, indicator overlay, and analytics needs. |

---

## 4. Consequences, Costs & Risks

- **No Free Auto-Admin UI:** Choosing FastAPI over Django means `K1` (LMS authoring) and `M1` (Admin data-health) use purpose-built React admin routes instead of Django Admin. This produces better UX and consistent RBAC (`B4`), at minor extra frontend effort already accounted for in `M1`/`K1`.
- **Chart Accessibility (`WCAG 2.1 AA`):** Canvas-based candlestick charts (`Lightweight Charts`) do not natively expose table semantics to screen readers. **Mitigation:** Pair interactive charts with keyboard timeframe controls, accessible summary statistics (`ARIA` live/label summaries), and tabular OHLCV/indicator export views (`TEST_STRATEGY.md`).
- **Reversibility:** Medium-to-High. Domain modules sit inside clean service boundaries; any compute-heavy domain (e.g., `trading_lab` vectorized runs or `market_data` ingestion workers) can later run in a dedicated worker container or service without changing public APIs.
