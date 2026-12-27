# Stock Intelligence Platform

A modular research and decision-support platform for Indian equities and mutual funds. The product is broader than a screener: it combines learning, discovery, research, trading practice, portfolio analysis and journaling.

## Start here
- [Master Blueprint](MASTER_BLUEPRINT.md) — product scope, module requirements, architecture principles, phased delivery, AI operating model and task prompts.
- [Contribution Guide](CONTRIBUTING.md) — human and AI-agent workflow, branch/commit/PR conventions, labels, review rules and Definition of Done.
- [AI Agent Instructions](AGENTS.md) — non-negotiable engineering and financial-integrity rules for coding agents.
- [Jira and GitHub Workflow](docs/planning/JIRA_WORKFLOW.md) — Jira (`SIP`) and GitHub lifecycle, linkage conventions and source-of-truth rules.
- [Project Checkpoint](docs/planning/CHECKPOINT.md) — current phase, task status, blockers and evidence.
- [Task Tracker](docs/planning/TASK_TRACKER.csv) — 50-task register mapped to Jira keys (`SIP-14`–`SIP-61`, `SIP-63`, `SIP-64`).
- [Delivery Roadmap](docs/planning/ROADMAP.md) — phase outcomes and exit gates.
- [Open Decisions](docs/requirements/OPEN_DECISIONS.md) — decisions requiring product-owner approval.
- [Architecture Decisions (ADRs)](docs/adr/README.md) — Phase 0 approved stack, storage, licensing, and compliance ADRs.
- [Domain Boundaries](docs/architecture/DOMAIN_BOUNDARIES.md) — 12-domain modular monolith dependency rules (`backend/` + `frontend/`).
- [Local Dev Setup](docs/operations/LOCAL_DEV_SETUP.md) — reproducible Docker Compose setup (`TimescaleDB`, `Redis/Celery`, `Elasticsearch`, `FastAPI`, `Vite`), `.env.example`, and health checks (`SIP-18` / `B2`).

## Main product navigation
1. Academy (LMS)
2. Stock Screener
3. Trading Lab
4. Portfolio
5. AI Research
6. Trade Journal

Company detail, fundamental research, technical analysis and mutual-fund analysis support these main areas.

## Current status
Phase 0 (`A1`–`A3`) and Phase 1 (`B1`–`B4`: skeleton, local environment, CI, authentication) are complete. Phase 2 has started with the instrument master (`C1` / `SIP-21`). See [LOCAL_DEV_SETUP.md](docs/operations/LOCAL_DEV_SETUP.md), [backend/README.md](backend/README.md), [frontend/README.md](frontend/README.md), and [CHECKPOINT.md](docs/planning/CHECKPOINT.md) before starting work.

## Working agreement
Jira (`SIP`) is the source of truth for task planning, ownership, dependencies, and status (`To Do`, `In Progress`, `Done`); GitHub is the source of truth for code, branches, commits, pull requests, and CI; and this repository holds canonical product, architecture, and governance documentation. Preserve requirements labelled **Agreed**, and do not treat **Proposed** or **Open Decision** items as settled. Every task must satisfy acceptance criteria, automated tests, and independent/product-owner review before it is marked `Done`.
