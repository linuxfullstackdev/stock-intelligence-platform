# Project Checkpoint — Stock Intelligence Platform

**Last updated:** 2026-12-27  
**Repository:** https://github.com/linuxfullstackdev/stock-intelligence-platform  
**Jira project:** https://linuxfullstackdev.atlassian.net/jira/software/projects/SIP/boards  
**Canonical scope:** [MASTER_BLUEPRINT.md](../../MASTER_BLUEPRINT.md)  
**Requirements matrix:** [REQUIREMENTS_MATRIX.md](REQUIREMENTS_MATRIX.md)  
**Open decisions register:** [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md)  
**Architecture decisions (ADRs):** [docs/adr/README.md](../adr/README.md)  
**Test strategy:** [TEST_STRATEGY.md](TEST_STRATEGY.md)  
**Contribution guide:** [CONTRIBUTING.md](../../CONTRIBUTING.md)  
**Jira & GitHub workflow:** [JIRA_WORKFLOW.md](JIRA_WORKFLOW.md)  
**Task register:** [TASK_TRACKER.csv](TASK_TRACKER.csv)

## Current project snapshot

- **Overall state:** Phase 1 (`B1`–`B4`) completed; Phase 2 (`C1` / `SIP-21`) in progress, with Docker dev packaging/validation hotfix (`SIP-18`) merged in PR #58 (`f9cdd1e`).
- **Current phase:** Phase 2 — Market data and fundamentals (`C1` / `SIP-21` active).
- **Task inventory:** 52 tracked tasks (`SIP-14`–`SIP-61`, `SIP-63`–`SIP-66`) across 11 delivery phases.
- **Completed tasks (Jira `Done`):** 7 (`A3` / `SIP-16`, PR #51 `33b5497`; `A1` / `SIP-14`, PR #52 `9f15715`; `A2` / `SIP-15`, PR #53 `4b34741`; `B1` / `SIP-17`, PR #54 `2172f7b`; `B2` / `SIP-18` local dev environment, PR #55 `10db7b6`; `B3` / `SIP-19` CI, linting and test framework, PR #56 `161661a`; `B4` / `SIP-20` auth, RBAC and profile, PR #57 `565ed93`).
- **In progress (Jira `In Progress`):** `C1` (`SIP-21` — Instrument/security master, depends on `A1, A2`); parallel pre-work hotfix on `SIP-18` fixed Celery `packaging` dependency, Alembic copy in `backend/Dockerfile`, `make migrate`, and `.gitignore`-aware `.env` checks in `validate_repo.py`.
- **Source of truth:** Jira (`SIP`) is the source of truth for task planning, ownership, dependencies, and status (`To Do`, `In Progress`, `Done`). GitHub is the source of truth for code, branches, commits, pull requests, and CI.
- **Phase 0 → Phase 1 readiness:** Phase 0 (`A1`–`A3`) is complete in Jira. Live market-data vendor accounts/T&Cs (`C2`) and public-SaaS legal sign-off (`M4`) remain tracked as external downstream gates in [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md).

## Delivery phase status

| Phase | Name | Status | Planned exit evidence |
|---:|---|---|---|
| 0 | Product discovery and repository governance | Done | Approved MVP scope (`A1`), initial ADRs & test strategy (`A2`), repo workflow (`A3`) |
| 1 | Platform foundation | Done | Reproducible dev setup, CI checks, and auth/RBAC foundation (`B1`–`B4` Done) |
| 2 | Market data and fundamentals | In Progress | Instrument master (`C1` in progress), approved sources, ingestion, and formulas |
| 3 | Stock Screener MVP | To Do | Working screener API/UI, explainable filters, saved screens and known-answer tests |
| 4 | Technical analysis and research views | To Do | Validated indicators, charts and company research views |
| 5 | Mutual Fund Screener | To Do | Scheme master, NAV history, return analytics and comparison |
| 6 | Portfolio | To Do | Reconciled transaction ledger, holdings and cash-flow-aware returns |
| 7 | Trading Lab | To Do | Reproducible backtests with leakage and cost controls |
| 8 | AI Research | To Do | Evidence-grounded AI research with evaluation and privacy checks |
| 9 | Academy and Trade Journal | To Do | LMS/search/progress and private trade journaling |
| 10 | Hardening and release | To Do | Security, performance, backup/restore and release sign-off |

## Task status register

| ID | Jira | Task | Phase | Priority | Status | Gate / dependency |
|---|---|---|---:|---|---|---|
| A3 | SIP-16 | Repository standards and contribution guide | 0 | P0 | Done | None (predecessor to A1; PR #51 merged `33b5497`) |
| A1 | SIP-14 | Product requirements baseline | 0 | P0 | Done | A3 (`SIP-16`; PR #52 merged `9f15715`) |
| A2 | SIP-15 | Architecture decision records | 0 | P0 | Done | A1 (`SIP-14`; PR #53 merged `4b34741`) |
| B1 | SIP-17 | Architecture and domain module skeleton | 1 | P0 | Done | A1–A3; PR #54 merged `2172f7b` |
| B2 | SIP-18 | Local development environment | 1 | P0 | Done | `A2, B1`; PR #55 merged `10db7b6` |
| B3 | SIP-19 | CI, linting and test framework | 1 | P0 | Done | `A3, B1`; PR #56 merged `161661a` |
| B4 | SIP-20 | Authentication, authorization and profile | 1 | P1 | Done | `B1, B2, B3`; PR #57 merged `565ed93` |
| B5 | SIP-63 | Auth hardening: login rate limits and audit logs | 1 | P1 | In Progress | `B4`; spec in `docs/tasks/auth-hardening.md`; required before any deployment outside the owner's machine |
| C1 | SIP-21 | Instrument/security master | 2 | P0 | In Progress | `A1, A2`; built on `feature/SIP-21-instrument-master`, spec in `docs/tasks/instruments.md`; awaiting owner review |
| C2 | SIP-22 | Provider adapter and source registry | 2 | P0 | In Progress | `A2`; owner chose Upstox; built on `feature/SIP-22-source-registry`, spec in `docs/tasks/source-registry.md` |
| C3 | SIP-23 | Market-data ingestion pipeline | 2 | P0 | In Progress | `C1, C2`; built on `feature/SIP-23-price-ingestion`, spec in `docs/tasks/price-ingestion.md` |
| C4 | SIP-24 | Corporate actions and adjusted prices | 2 | P1 | In Progress | `C1, C2, C3`; formulas approved 2027-01-01; spec in `docs/tasks/corporate-actions.md` |
| C5 | SIP-25 | Data quality and freshness monitoring | 2 | P0 | In Progress | `C2, C3`; built on `feature/SIP-25-data-quality`, spec in `docs/tasks/data-quality.md` |
| C6 | SIP-65 | NSE security list from Upstox | 2 | P0 | In Progress | `C1, C2, C3`; built on `feature/SIP-65-security-list`, spec in `docs/tasks/security-list.md` |
| C7 | SIP-66 | Today's prices, refreshed every 15 minutes | 2 | P0 | In Progress | `C2, C3, C6`; spec in `docs/tasks/latest-prices.md` |
| D1–D3 | SIP-26–SIP-28 | Fundamentals and formulas | 2 | P0/P1 | To Do | Data and metric definitions (`ADR-004`) |
| E1–E5 | SIP-29–SIP-33 | Stock Screener | 3 | P0–P2 | To Do | Instrument, data and formula layers |
| E6 | SIP-64 | Frontend stack: Tailwind, shadcn/ui, TanStack Router and generated API types | 3 | P2 | In Progress | `B1, B3`; required before `E3` |
| F1–F4 | SIP-34–SIP-37 | Company detail and technical analysis | 4 | P1/P2 | To Do | Market data, indicator definitions, charting (`ADR-002`) |
| G1–G3 | SIP-38–SIP-40 | Mutual Fund Screener | 5 | P1/P2 | To Do | Fund data provider & `TRI` rules (`ADR-004`) |
| H1–H3 | SIP-41–SIP-43 | Portfolio | 6 | P1/P2 | To Do | Auth, instrument and portfolio `FIFO`/CSV scope (`ADR-004`) |
| I1–I4 | SIP-44–SIP-47 | Trading Lab | 7 | P2 | To Do | Point-in-time data and indicators (`ADR-001`, `ADR-004`) |
| J1–J4 | SIP-48–SIP-51 | AI Research | 8 | P1/P2 | To Do | Source licences, BYOK provider & privacy controls (`ADR-004`) |
| K1–K4 | SIP-52–SIP-55 | Academy (LMS) | 9 | P2 | To Do | Content rights & Elasticsearch ADR (`ADR-003`, `ADR-004`) |
| L1–L2 | SIP-56–SIP-57 | Trade Journal | 9 | P2 | To Do | Auth and privacy |
| M1–M4 | SIP-58–SIP-61 | Hardening and release | 10 | P0/P1 | To Do | Foundation, feature implementation & `#14` legal gate |

[TASK_TRACKER.csv](TASK_TRACKER.csv) mirrors all 50 Jira tasks (`SIP-14`–`SIP-61`, `SIP-63`, `SIP-64`), owners, dependencies, and acceptance evidence. Jira remains the live source of truth for task status (`To Do`, `In Progress`, `Done`).

## Open decisions & ADR governance

The canonical 14-item decision register is maintained in [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md) (`#1`–`#14`) and cross-referenced to `ADR-001`–`ADR-004` in [docs/adr/README.md](../adr/README.md):

- **Phase 0 ADRs (`SIP-15` / `A2` Done):** `ADR-001`–`ADR-004` establish product model (`#11`), NSE-first scope (`#1`), EOD + 15-min delayed intraday (`#4`), historical depth (`#7`), application & charting stack (`#5`, `#8`), TimescaleDB + Celery/Redis + Elasticsearch VPS memory budget (`#5`, `#12`), financial/MF/Portfolio conventions (`#6`, `#9`), AI BYOK/privacy (`#10`), and Academy media (`#13`).
- **External execution gates remaining post-`A2`:** Confirmed vendor accounts/T&Cs in `C2` (`#2`, `#3`), formula/indicator fixture validation in `D2`/`F2`, numeric AI eval thresholds in `J4`, and formal SEBI/DPDP legal sign-off (`#14`) before any multi-user public launch (`M4`).

## Follow-up work added after the initial plan

- **Auth hardening (`B5` / `SIP-63`):** login rate limits and audit logs. Required before any deployment outside the owner's machine (`MASTER_BLUEPRINT.md` Sec 2.5).
- **Frontend stack (`E6` / `SIP-64`):** add Tailwind CSS, shadcn/ui, TanStack Router and OpenAPI type generation in CI. Required before the screener UI (`E3`, `ADR-002`).

## Issue tracking policy

Jira (`SIP`) is the canonical task-management system. Do not create new tasks or maintain a second task board in GitHub Issues. Historical GitHub Issues (`#1`–`#49`, with `#20` closed as duplicate of `#19` / `E4`) remain linked in [TASK_TRACKER.csv](TASK_TRACKER.csv) and Jira descriptions for traceability only.

## Checkpoint update procedure

At session start: read [AGENTS.md](../../AGENTS.md), [MASTER_BLUEPRINT.md](../../MASTER_BLUEPRINT.md), [CONTRIBUTING.md](../../CONTRIBUTING.md), [JIRA_WORKFLOW.md](JIRA_WORKFLOW.md), this file, [TASK_TRACKER.csv](TASK_TRACKER.csv), relevant ADRs, and the Jira task (`SIP-XX`). Select one task and verify dependencies.

At session end: keep Jira and repository status terminology aligned (`To Do`, `In Progress`, `Done`). If work is blocked, leave Jira in its current status and add a `Blocked:` comment in Jira (do not invent a separate `Blocked` status). Follow the team or solo-owner review workflow in [CONTRIBUTING.md](../../CONTRIBUTING.md), keeping GitHub formal approval, independent technical review, and product-owner acceptance distinct. Agents must never merge PRs, submit an approval review, approve their own work, or mark Jira `Done`; leave acceptance for the product owner. Add a dated change-log entry.

## Copy-ready prompt for any coding agent

> You are working on Stock Intelligence Platform (`SIP-XX`: `https://linuxfullstackdev.atlassian.net/browse/SIP-XX`). Read `AGENTS.md`, `MASTER_BLUEPRINT.md`, `CONTRIBUTING.md`, `docs/planning/CHECKPOINT.md`, `docs/planning/JIRA_WORKFLOW.md`, `docs/planning/TASK_TRACKER.csv`, and relevant ADRs. Confirm the Jira key, acceptance criteria, dependencies, and status. Work only on that task on a `SIP-XX` branch with `SIP-XX` commit messages. Do not silently change agreed requirements or settle open decisions. Do not invent market/financial data or test results. Add tests and documentation, run checks, and open a `[SIP-XX]` PR using `.github/pull_request_template.md`. Report branch, commit SHA, PR URL, changed files, commands/tests actually run and results, acceptance criteria met/not met, risks, and evidence. Update `CHECKPOINT.md` and `TASK_TRACKER.csv` as `In Progress`, and leave Jira in `In Progress` (or add a `Blocked:` comment if blocked); do not merge the PR, submit an approval review, approve your own work, or mark Jira `Done`.

## Change log

| Date | Update |
|---|---|
| 2026-12-01 | Initial checkpoint committed to GitHub. |
| 2026-12-01 | Published README, AGENTS.md, master blueprint, roadmap, open decisions, requirements matrix, and task register (expanded to 48 tracked tasks with GitHub issue links). Documentation baseline awaiting owner review; no application implementation tasks started. |
| 2026-12-01 | `SIP-16` (A3): Added `CONTRIBUTING.md`, reconciled `AGENTS.md`, `README.md`, `JIRA_WORKFLOW.md`, `CHECKPOINT.md`, `.github/pull_request_template.md`, and `TASK_TRACKER.csv` with Jira (`To Do`/`In Progress`/`Done` and `Jira Key` mapping), and resolved the A1/A3 dependency cycle to `A3 → A1 → A2`. |
| 2026-12-02 | `SIP-16` (A3): Corrected PR review policy across `CONTRIBUTING.md`, `.github/pull_request_template.md`, `JIRA_WORKFLOW.md`, `AGENTS.md`, and `CHECKPOINT.md` to document Path A (team workflow) and Path B (solo-owner workflow) and distinguish GitHub formal approval, independent technical review, and product-owner acceptance. |
| 2026-12-02 | `SIP-14` (A1): Created comprehensive traceable `docs/planning/REQUIREMENTS_MATRIX.md` (106 requirements across 20 areas: 48 Agreed, 37 Proposed, 21 Open Decision, plus conflicts/gaps/unmeasurable criteria); A3 PR #51 merged (`33b5497`); A1 remains `In Progress` pending product-owner review. |
| 2026-12-03 | `SIP-14` (A1): Recorded product-owner alignment on canonical Phase 0 docs, personal-first/NSE-first MVP with EOD + 15-min delayed intraday, 25+ screener ratio suite, financial/MF/INR/IST conventions, SLOs, and `WCAG 2.1 AA` in `REQUIREMENTS_MATRIX.md` Sec 3.6; stack/infra/AI ADRs queued for `SIP-15` (A2) after PR #52 review. |
| 2026-12-03 | `SIP-15` (A2): Owner marked `A3` (`SIP-16`) and `A1` (`SIP-14`) `Done` in Jira (`PR #52` merged `9f15715`) and transitioned `A2` (`SIP-15`) to `In Progress`; drafted [docs/adr/README.md](../adr/README.md), `ADR-001`–`ADR-004`, and [TEST_STRATEGY.md](TEST_STRATEGY.md), and reconciled [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md), `CHECKPOINT.md`, and `TASK_TRACKER.csv` (awaiting `A2` owner review). |
| 2026-12-06 | `SIP-17` (B1): Owner marked `A2` (`SIP-15`) `Done` in Jira (`PR #53` merged `4b34741`) and moved `B1` (`SIP-17`) to `In Progress`; scaffolded 12-domain FastAPI modular monolith (`backend/`), React/Vite/TypeScript skeleton (`frontend/`), [DOMAIN_BOUNDARIES.md](../architecture/DOMAIN_BOUNDARIES.md), and automated boundary/finance/API tests (awaiting `B1` PR review). |
| 2026-12-07 | `SIP-18` (B2): Owner marked `B1` (`SIP-17`) `Done` in Jira (`PR #54` merged `2172f7b`) and moved `B2` (`SIP-18`) to `In Progress`; added `docker-compose.yml` (`TimescaleDB`, `Redis/Celery`, capped `Elasticsearch`, `backend`, `frontend`), `.env.example`, `/health/ready`, `Makefile`, [LOCAL_DEV_SETUP.md](../operations/LOCAL_DEV_SETUP.md), and readiness tests. |
| 2026-12-07 | `SIP-19` (B3): Owner marked `B2` (`SIP-18`) `Done` in Jira (`PR #55` merged `10db7b6`) and moved `B3` (`SIP-19`) to `In Progress`; added [ci.yml](../../.github/workflows/ci.yml), [validate_repo.py](../../scripts/validate_repo.py), `registry.test.ts`, `Makefile` CI targets, and backend `ruff`/`mypy` compliance cleanups. |
| 2026-12-07 | `SIP-20` (B4): Owner marked `B3` (`SIP-19`) `Done` in Jira (`PR #56` merged `161661a`) and moved `B4` (`SIP-20`) to `In Progress`; implemented Argon2id + PyJWT `HS256` auth, SQLAlchemy `users`/`refresh_tokens` + Alembic migration `20261207_0001`, least-privilege RBAC, `/auth/*`, `/me`, `/admin/users*`, frontend contracts, and unit tests. |
| 2026-12-10 | `SIP-18` (B2 hotfix): Owner merged `PR #57` (`565ed93`), marked `B4` (`SIP-20`) `Done` and `C1` (`SIP-21`) `In Progress` in Jira; added missing `packaging>=24.0` runtime dep for Celery Redis transport, copied `alembic.ini` + `migrations/` in `backend/Dockerfile`, added `make migrate` + port-conflict troubleshooting docs, and updated `validate_repo.py` to ignore untracked `.gitignore`d `.env` files locally while catching committed `.env` files. |
| 2026-12-27 | Owner confirmed `ADR-001`–`ADR-004` as approved; aligned blueprint, roadmap and README with them (MVP data and metrics, `C1` in Phase 2, two-level AI consent); added the CI format check, `CLAUDE.md`, and two follow-up items. |
| 2026-12-27 | Clarification: `PR #57` contains only `SIP-20`. The `SIP-18` hotfix described in the 2026-12-10 entry (`6af51a0`, `51ce98c`) was merged separately in `PR #58` (`f9cdd1e`). |
| 2026-12-28 | Added `B5` (`SIP-63`) and `E6` (`SIP-64`) to Jira, the tracker and this file (50 tasks). Epic `SIP-2` renamed to "B — Platform foundation". |
| 2026-12-28 | `C1` (`SIP-21`): added permanent instrument IDs, dated ISIN/name/listing history, snapshot reconciliation with conflict reporting, and signed-in lookup, search and history endpoints. Tested with synthetic data only; no vendor source is connected. |
| 2026-12-28 | `C2` (`SIP-22`): owner chose Upstox for daily and 15-minute prices, with NSE files as an option. Added the source registry, admin approval, rate limiter and Upstox adapter. Not yet called against the real service. Rule for `C3` onwards: `PERSONAL_ONLY` data may be shown only to the owner's account. |
| 2026-12-28 | `C3` (`SIP-23`): added price storage, ingestion runs, raw responses, and a scheduled download that is off by default. Tested with synthetic data only. No real securities are loaded yet, so there is nothing to fetch. |
| 2026-12-28 | `C6` (`SIP-65`): added to Jira and the tracker (51 tasks). Loads NSE shares, ETFs, REITs and InvITs from Upstox's daily file. Instrument endpoints are limited to the approving admin once the source is approved. Tested with synthetic data only. |
| 2026-12-28 | `C5` (`SIP-25`): owner approved the limits for trading days, old data, gaps and large moves. Added a daily report per price feed. Tested with synthetic data only. |
| 2026-12-28 | `B5` (`SIP-63`): owner approved the sign-in limits and keeping the security log for 1 year. Built with tests; also fixed a refresh token that could be used twice at once. |
| 2026-12-29 | `C3` (`SIP-23`): first real Upstox test on the owner's computer. The security list loaded (3,654 securities). Candle-time checks were corrected for older daily candles and special sessions. Findings are in `docs/tasks/price-ingestion.md`. The scheduled download is still off. |
| 2026-12-29 | Owner started the full price-history download on their computer (10 years daily, 2 years of 15-minute). |
| 2026-12-29 | `C7` (`SIP-66`): added to Jira and the tracker (52 tasks). Owner approved refreshing the latest price of every security each 15 minutes, a 30-minute limit for "old", and keeping only the newest figures. |
| 2026-12-28 | `E6` (`SIP-64`): app shell with a route per module, Tailwind and shadcn/ui, and API types generated from the backend and checked in CI. Gemini wrote the frontend code from `docs/tasks/frontend-stack.md`. |
