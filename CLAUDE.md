# Read first (ultra important)
`README.md` and `MASTER_BLUEPRINT.md` hold the full context of what must be built.
Read both before planning or changing anything. This file only summarises and points.
Then read `AGENTS.md` (non-negotiable rules) and `docs/planning/CHECKPOINT.md` (live status).

# Roles
You are the lead. Gemini is your junior developer. ChatGPT is the independent reviewer.

# Workflow, one module at a time
1. Write the spec and tests in docs/tasks/<module>.md.
2. Delegate the coding:
   agy --model gemini-4-hydrogen-low --add-dir . \
     --settings '{"permissions":{"allow":["write_file(/Users/linuxfullstackdev/projects/WealthBuilder/stock-intelligence-platform)"]}}' \
     -p "Implement docs/tasks/<module>.md. Change only the files it lists."
3. Confirm files actually changed (git diff). Review and run tests.
4. Send corrections back to Gemini. After 2 failed rounds, fix it yourself.
5. Show me the result and wait for approval before committing.

Independent review, before step 5, for schema, ingestion, authentication and financial formulas:
- Run `make validate-repo` first. If it fails, stop: it catches a tracked `.env` and known keys.
- Then run ChatGPT through the Codex CLI on a copy without ignored files:
   R=$(mktemp -d); git add -N .; git diff HEAD > $R/REVIEW.diff
   git ls-files -co --exclude-standard | rsync -a --files-from=- ./ $R/
   codex exec -m gpt-6-luna --effort high -s read-only --skip-git-repo-check --ephemeral \
     -C $R -o $R/review.md "Review REVIEW.diff against docs/tasks/<module>.md. Use the code-review
     and formula-validation prompts in MASTER_BLUEPRINT.md section 8. Change nothing." < /dev/null
- An error or an empty `review.md` means no review happened. Tell me; never report it as passed.
- Check each finding against the code, fix the real ones, and record all of them in the PR.
- Never call this a GitHub approval.

Each module maps to one Jira task. Put its `SIP-XX` key in the spec, branch
(`feature/SIP-XX-short-name`), every commit message and the PR title (`[SIP-XX] ...`).

# You write these yourself
Database schema, data ingestion, indicator calculations, authentication, and all other
financial formulas (ratios, price adjustments, fund returns, P&L, XIRR, backtest metrics).

# Never
- Edit tests just to make them pass, or commit secrets.
- Merge a PR, approve your own work, or mark a task `Done`. Only the owner does.
- Settle an item marked Proposed or Open decision. Ask me.
- Invent market data, company facts, citations or test results.
- Read the full dataset into context (see Data rules).

# Project goal and scope
A research and decision-support platform for Indian equities and mutual funds. It is not
a trading adviser. Every number must trace back to its source, formula and timestamp.
- Main areas: Academy, Stock Screener, Trading Lab, Portfolio, AI Research, Trade Journal.
- Supporting: company detail, fundamentals, technicals, mutual funds, accounts and admin.
- MVP: end-of-day and 15-minute delayed data, 25+ fundamental metrics (ADR-001).
- Direction: personal use first, NSE first, with a schema ready for BSE and more users.
- Out of scope unless approved: order execution, custody, storing broker credentials,
  autonomous trading, personalised advice, unlicensed redistribution, scraping.

# Tech stack
- Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Celery.
- Data: PostgreSQL 16 with TimescaleDB, Redis 7, Elasticsearch 8 (Academy search only).
- Frontend: React 18, Vite, TypeScript, TanStack Query and Table, Lightweight Charts, Recharts.
- Auth: Argon2id passwords, HS256 JWT access tokens, rotating refresh tokens.
- Local: Docker Compose, 8 services. CI: GitHub Actions.

# Folder structure
- `backend/src/sip_platform/api/` - app factory and health endpoints
- `backend/src/sip_platform/core/` - settings, database, errors, domain registry, readiness
- `backend/src/sip_platform/shared_finance/` - Decimal, timezone and provenance helpers
- `backend/src/sip_platform/domains/<domain>/` - 12 domains: contracts, service, router
- `backend/src/sip_platform/workers/` - Celery app
- `backend/migrations/versions/` - Alembic migrations
- `backend/tests/` - all backend tests
- `frontend/src/domains/` - the same 12 domain keys as the backend
- `infra/postgres/init/` - database bootstrap SQL
- `scripts/validate_repo.py` - checks links, task tracker and secrets
- `docs/` - see the index at the end; `docs/tasks/` - module specs (create on first use)

# Commands
Run from the repo root unless a `cd` is shown.

Install:
- Backend: `cd backend && python3.12 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"`
- Frontend: `cd frontend && npm install`

Run:
- `make up` starts everything and creates `.env` if missing; then `make migrate`
- `make ps`, `make logs`, `make health`, `make down`
- App at http://localhost:5173, API at http://localhost:8000

Test:
- Backend, as CI does: `cd backend && pytest -v` (one file: `pytest tests/test_shared_finance.py`)
- Backend from the root, without pytest: `make test-backend`
- Frontend: `cd frontend && npm test`

Lint, types and repo checks (CI runs all of these):
- `cd backend && ruff check src tests ../scripts/validate_repo.py && mypy src`
- `cd backend && ruff format --check src tests ../scripts/validate_repo.py`
- `cd frontend && npm run typecheck && npm run build`; after an API change, `docs/tasks/frontend-stack.md`
- `make validate-repo` and `make compose-config`

# Coding conventions
- Ruff with line length 100; mypy strict; TypeScript strict. No untyped code.
- A domain may import another domain only through its `contracts.py` or package exports.
- Only `market_data` and `ai_research` may have `adapters/`. No other module imports them.
- `core` and `shared_finance` never import from `domains` or `api`.
- Contracts are frozen Pydantic models. Request bodies also use `extra="forbid"`.
- Raise the errors in `core/exceptions.py`; `api/app.py` maps them to HTTP codes.
- Schema changes go through Alembic only. Import new models in `backend/migrations/env.py`.
- Scope every query on user-owned data by `user_id`.
- Private data reaches an AI provider only if the account setting and that request both opt in.
- Parameterise all SQL. Allowlist filter fields and operators.
- Add or rename a domain in the backend registry and the frontend registry together.
- Test normal, boundary, invalid-input and failure cases.
- UI views handle loading, empty, partial, stale and error states.

# Data rules
Sources:
- The owner chose Upstox for daily and 15-minute prices (2026-12-28), personal use only. NSE files
  are an option, but their terms are unread. A source works only once an admin approves it.
- Direction: official NSE end-of-day files, AMFI NAV files, and personal broker or licensed
  APIs within their written terms. No scraping.
- Until then use only fixtures labelled `SYNTHETIC`.

API limits:
- Never guess one. Each source's limit, permitted use, retention and attribution are in the
  `source_registry` table (seeded by migration `20261228_0003`), and adapters obey them.

Historical data storage (ADR-003, built in C3):
- TimescaleDB hypertables `price_bars_eod` (10+ years, 1-year chunks) and
  `price_bars_intraday_15m` (1-2 years, 1-month chunks), compressed after 90 days.
- Prices and ratios are `NUMERIC`, never float. Timestamps are stored in UTC, shown in IST.
- Raw observations are immutable. Raw, normalized and derived data stay separate.
- Ingestion is idempotent and records source, source time, ingestion time and adjustment basis.
- Never mix `EOD`, `DELAYED_15M`, `LIVE` and `SYNTHETIC` data in one series.

Never read the full dataset into context:
- Expected size is tens of millions of rows. Do not open, print or dump data files or tables.
- Inspect with the schema, `COUNT`, `MIN`/`MAX`, aggregates, or `LIMIT 20` on named columns.
- Process data in SQL or in scripts that print a short summary.
- Keep test fixtures small. Never commit vendor data. Repeat this rule in Gemini specs.

# Calculation rules
Where each formula is defined (the first two exist today; the rest are planned):
- Decimal, rounding, safe division: `shared_finance/decimals.py`
- Split and bonus adjustment: `domains/market_data/adjustments.py` (C4); use `get_series`
- Fundamental ratios: versioned formula registry in `domains/fundamentals/` (D2, D3)
- Technical indicators: `domains/technicals/` (F2)
- Fund returns and risk: `domains/mutual_funds/` (G2)
- FIFO, P&L and XIRR: `domains/portfolio/` (H2)
- Backtest metrics: `domains/trading_lab/` (I3)
- Conventions for all of them: `docs/adr/ADR-004-data-licensing-financial-conventions-and-compliance.md` section 2.2

Exact ratio and indicator formulas are not locked yet. Get them approved in the module spec.

Rules:
- `Decimal` only, `ROUND_HALF_UP`. Missing is `None` with a `MissingReason`, never 0.
- Document numerator, denominator, unit, period, adjustment basis and null behaviour.
- TTM is the last 4 reported quarters. Never mix consolidated and standalone figures.
- Indicators use split and bonus adjusted prices and return `None` during warm-up.
- No look-ahead or survivorship bias in backtests. LLMs explain numbers, never compute them.

How each formula is verified:
1. Work out expected values by hand and show the working in the test. Never copy code output.
2. Cover negatives, zero denominators, missing inputs, warm-up, rounding and corporate actions.
3. Get the ChatGPT review described in the workflow, using the formula-validation prompt in
   `MASTER_BLUEPRINT.md` section 8.

# Current status (2026-12-27)
`docs/planning/CHECKPOINT.md` and Jira are the live record. Update this when a task changes.
- Done: A1-A3 governance, B1 skeleton, B2 Docker setup (with the SIP-18 fix), B3 CI, B4 auth, roles and profile.
- Merged, awaiting owner sign-off: C1 instrument master and C2 source registry with Upstox adapter.
- In progress: C4 splits and bonuses (SIP-24), C7 latest prices (SIP-66), C3 price ingestion, C5 data quality, C6 security list (first real test 2026-12-29).
- Not started: D1-D3 fundamentals, E screener, F technicals, G mutual funds,
  H portfolio, I trading lab, J AI research, K academy, L journal, M hardening.
- 10 of 12 domains are skeletons, and every frontend page is a placeholder with no login screen.
- In progress: B5 (SIP-63) sign-in limits and security log, needed before any deployment.
- In progress: E6 (SIP-64) app shell, routes and generated API types, needed before E3.

# Document index
Always, before any work:
- `README.md`, `MASTER_BLUEPRINT.md` - what to build and why (blueprint section 3: modules)
- `AGENTS.md` - engineering and data-integrity rules
- `docs/planning/CHECKPOINT.md` - what is done, active and blocked

When the task needs it:
- `docs/planning/TASK_TRACKER.csv` - picking a task; dependencies and acceptance criteria
- `docs/planning/REQUIREMENTS_MATRIX.md` - writing a spec; search it by `REQ-` id or module
- `docs/requirements/OPEN_DECISIONS.md` - before assuming any product or vendor choice
- `docs/planning/ROADMAP.md` - checking phase order and exit gates
- `docs/planning/TEST_STRATEGY.md` - writing tests or fixtures
- `docs/architecture/DOMAIN_BOUNDARIES.md` - adding imports, modules or adapters
- `docs/adr/README.md` - finding which ADR covers a decision
- `docs/adr/ADR-001-product-model-exchange-and-mvp-scope.md` - scope, exchange, history depth
- `docs/adr/ADR-002-modular-monolith-and-application-stack.md` - stack, frontend, charts
- `docs/adr/ADR-003-storage-timeseries-jobs-search-and-vps-budget.md` - schema, ingestion, jobs
- `docs/adr/ADR-004-data-licensing-financial-conventions-and-compliance.md` - data, formulas, AI
- `docs/operations/LOCAL_DEV_SETUP.md` - setup, health checks, port conflicts
- `CONTRIBUTING.md`, `docs/planning/JIRA_WORKFLOW.md` - branches, commits, PRs, review
- `backend/README.md`, `frontend/README.md` - working in that folder
- `docs/requirements/requirements-matrix.md` - history only; superseded by the matrix above
