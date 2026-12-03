# Project Checkpoint — Stock Intelligence Platform

**Last updated:** 3 December 2026  
**Repository:** https://github.com/linuxfullstackdev/stock-intelligence-platform  
**Jira project:** https://linuxfullstackdev.atlassian.net/jira/software/projects/SIP/boards  
**Canonical scope:** [MASTER_BLUEPRINT.md](../../MASTER_BLUEPRINT.md)  
**Requirements matrix:** [REQUIREMENTS_MATRIX.md](REQUIREMENTS_MATRIX.md)  
**Contribution guide:** [CONTRIBUTING.md](../../CONTRIBUTING.md)  
**Jira & GitHub workflow:** [JIRA_WORKFLOW.md](JIRA_WORKFLOW.md)  
**Task register:** [TASK_TRACKER.csv](TASK_TRACKER.csv)

## Current project snapshot

- **Overall state:** Discovery / planning and repository governance; **application implementation has not started**.
- **Current phase:** Phase 0 — Product discovery and repository governance.
- **Task inventory:** 48 tracked tasks (`SIP-14`–`SIP-61`) across 11 delivery phases.
- **Completed implementation tasks:** 0. No application code tasks have started or completed. A task is `Done` only after acceptance criteria, tests, review, and product-owner acceptance are recorded in Jira.
- **In progress (Jira `In Progress`):** `A3` (`SIP-16`, repository governance standards — PR #51 merged to `main` at `33b5497`, awaiting product-owner transition to `Done` in Jira) and `A1` (`SIP-14`, requirements baseline — depends on `A3`; comprehensive matrix drafted at [REQUIREMENTS_MATRIX.md](REQUIREMENTS_MATRIX.md) with 106 traceable requirements, awaiting product-owner review and approval). `A2` (`SIP-15`) remains `To Do` pending `A1`.
- **Source of truth:** Jira (`SIP`) is the source of truth for task planning, ownership, dependencies, and status (`To Do`, `In Progress`, `Done`). GitHub is the source of truth for code, branches, commits, pull requests, and CI.
- **Data provider / exchange coverage / final stack:** Open decisions remain unresolved; keep dependent implementation tasks `To Do` (or comment `Blocked:` in Jira if active work is blocked).

## Delivery phase status

| Phase | Name | Status | Planned exit evidence |
|---:|---|---|---|
| 0 | Product discovery and repository governance | In Progress | Approved MVP scope, requirements matrix, initial ADRs, repo workflow and test strategy |
| 1 | Platform foundation and instrument master | To Do | Reproducible dev setup, CI checks and validated instrument master |
| 2 | Market data and fundamentals | To Do | Approved data source, ingestion, quality report and formula validation |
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
| A3 | SIP-16 | Repository standards and contribution guide | 0 | P0 | In Progress | None (predecessor to A1) |
| A1 | SIP-14 | Product requirements baseline | 0 | P0 | In Progress | A3 (`SIP-16`); owner review required |
| A2 | SIP-15 | Architecture decision records | 0 | P0 | To Do | A1 (`SIP-14`) |
| B1–B4 | SIP-17–SIP-20 | Platform foundation | 1 | P0/P1 | To Do | A1–A3 |
| C1–C5 | SIP-21–SIP-25 | Instrument and market-data platform | 2 | P0/P1 | To Do | Provider/licensing decisions |
| D1–D3 | SIP-26–SIP-28 | Fundamentals and formulas | 2 | P0/P1 | To Do | Data and metric definitions |
| E1–E5 | SIP-29–SIP-33 | Stock Screener | 3 | P0–P2 | To Do | Instrument, data and formula layers |
| F1–F4 | SIP-34–SIP-37 | Company detail and technical analysis | 4 | P1/P2 | To Do | Market data and indicator definitions |
| G1–G3 | SIP-38–SIP-40 | Mutual Fund Screener | 5 | P1/P2 | To Do | Fund data provider |
| H1–H3 | SIP-41–SIP-43 | Portfolio | 6 | P1/P2 | To Do | Auth, instrument and portfolio scope |
| I1–I4 | SIP-44–SIP-47 | Trading Lab | 7 | P2 | To Do | Point-in-time data and indicators |
| J1–J4 | SIP-48–SIP-51 | AI Research | 8 | P1/P2 | To Do | Source licences, provider and privacy decisions |
| K1–K4 | SIP-52–SIP-55 | Academy (LMS) | 9 | P2 | To Do | Content rights and search ADR |
| L1–L2 | SIP-56–SIP-57 | Trade Journal | 9 | P2 | To Do | Auth and privacy |
| M1–M4 | SIP-58–SIP-61 | Hardening and release | 10 | P0/P1 | To Do | Foundation and feature implementation |

[TASK_TRACKER.csv](TASK_TRACKER.csv) mirrors all 48 Jira tasks (`SIP-14`–`SIP-61`), owners, dependencies, and acceptance evidence. Jira remains the live source of truth for task status (`To Do`, `In Progress`, `Done`).

## Open decisions that gate implementation

1. Initial exchange universe: NSE only or NSE + BSE.
2. Market/fundamental data vendors, licence, field coverage, pricing, attribution, redistribution and retention rights.
3. EOD/delayed/live availability by module; intraday feasibility and cost.
4. Backend/frontend/database/time-series/cache/jobs/search/deployment ADRs.
5. Charting library and licence.
6. Financial metric definitions, period conventions, consolidated vs standalone and restatements.
7. Historical data depth and granularity.
8. Portfolio import scope and future broker integration.
9. AI providers, subscription vs API, data-sharing consent and budget.
10. Hosting budget, tenancy model, Academy content licensing and applicable legal/compliance review.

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