# Project Checkpoint — Stock Intelligence Platform

**Last updated:** 1 December 2026  
**Repository:** https://github.com/linuxfullstackdev/stock-intelligence-platform  
**Canonical scope:** [MASTER_BLUEPRINT.md](../../MASTER_BLUEPRINT.md)  
**Task register:** [TASK_TRACKER.csv](TASK_TRACKER.csv)

## Current project snapshot

- **Overall state:** Discovery / planning; application implementation has not started.
- **Current phase:** Phase 0 — Product discovery and repository governance.
- **Task inventory:** 48 tracked tasks across 11 delivery phases.
- **Completed implementation tasks:** 0. A task is Done only after acceptance criteria and evidence are reviewed.
- **In progress:** A1 (requirements baseline) and A3 (repository standards); baseline documents are now published and await product-owner review/approval.
- **Repository documentation:** Initial documentation baseline committed to main. See commit history.
- **Data provider / exchange coverage / final stack:** Not approved; keep dependent tasks blocked until decisions are documented.

## Delivery phase status

| Phase | Name | Status | Planned exit evidence |
|---:|---|---|---|
| 0 | Product discovery and repository governance | In Progress | Approved MVP scope, requirements matrix, initial ADRs, repo workflow and test strategy |
| 1 | Platform foundation and instrument master | Pending | Reproducible dev setup, CI checks and validated instrument master |
| 2 | Market data and fundamentals | Pending | Approved data source, ingestion, quality report and formula validation |
| 3 | Stock Screener MVP | Pending | Working screener API/UI, explainable filters, saved screens and known-answer tests |
| 4 | Technical analysis and research views | Pending | Validated indicators, charts and company research views |
| 5 | Mutual Fund Screener | Pending | Scheme master, NAV history, return analytics and comparison |
| 6 | Portfolio | Pending | Reconciled transaction ledger, holdings and cash-flow-aware returns |
| 7 | Trading Lab | Pending | Reproducible backtests with leakage and cost controls |
| 8 | AI Research | Pending | Evidence-grounded AI research with evaluation and privacy checks |
| 9 | Academy and Trade Journal | Pending | LMS/search/progress and private trade journaling |
| 10 | Hardening and release | Pending | Security, performance, backup/restore and release sign-off |

## Task status register

| ID | Task | Phase | Priority | Status | Gate / dependency |
|---|---|---:|---|---|---|
| A1 | Product requirements baseline | 0 | P0 | In Progress | A3; owner review required |
| A2 | Architecture decision records | 0 | P0 | Pending | A1 |
| A3 | Repository standards and contribution guide | 0 | P0 | In Progress | A1; finalize repo workflow |
| B1–B4 | Platform foundation | 1 | P0/P1 | Pending | A1–A3 |
| C1–C5 | Instrument and market-data platform | 2 | P0/P1 | Pending | Provider/licensing decisions |
| D1–D3 | Fundamentals and formulas | 2 | P0/P1 | Pending | Data and metric definitions |
| E1–E5 | Stock Screener | 3 | P0–P2 | Pending | Instrument, data and formula layers |
| F1–F4 | Company detail and technical analysis | 4 | P1/P2 | Pending | Market data and indicator definitions |
| G1–G3 | Mutual Fund Screener | 5 | P1/P2 | Pending | Fund data provider |
| H1–H3 | Portfolio | 6 | P1/P2 | Pending | Auth, instrument and portfolio scope |
| I1–I4 | Trading Lab | 7 | P2 | Pending | Point-in-time data and indicators |
| J1–J4 | AI Research | 8 | P1/P2 | Pending | Source licences, provider and privacy decisions |
| K1–K4 | Academy (LMS) | 9 | P2 | Pending | Content rights and search ADR |
| L1–L2 | Trade Journal | 9 | P2 | Pending | Auth and privacy |
| M1–M4 | Hardening and release | 10 | P0/P1 | Pending | Foundation and feature implementation |

The CSV is the row-level source of truth for all 48 task IDs, owners, dependencies and acceptance evidence.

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

## GitHub Issues

A dedicated GitHub Issue has been created for every task ID in TASK_TRACKER.csv. The CSV includes each issue URL. Issue #20 is a duplicate of canonical task E4 issue #19 and is closed as duplicate.

## Checkpoint update procedure

At session start: read AGENTS.md, MASTER_BLUEPRINT.md, this file, TASK_TRACKER.csv, relevant ADRs and the task issue. Select one task and verify dependencies.

At session end: update task status and evidence in both this file and the CSV. Keep tasks In Progress if acceptance is incomplete; use Blocked with a reason if a decision/dependency prevents progress. Mark Done only after tests, acceptance criteria and owner review are evidenced. Add a dated change-log entry.

## Copy-ready prompt for any coding agent

> You are working on Stock Intelligence Platform. Read AGENTS.md, MASTER_BLUEPRINT.md, CHECKPOINT.md, TASK_TRACKER.csv and relevant ADRs. Confirm the task ID, acceptance criteria, dependencies and status. Work only on that task. Do not silently change agreed requirements or settle open decisions. Do not invent market/financial data. Add tests and documentation. At the end, report changed files, commands/tests actually run and results, acceptance criteria met/not met, risks and evidence links. Update the checkpoint and CSV. Do not mark Done; leave that for product-owner review.

## Change log

| Date | Update |
|---|---|
| 2026-12-01 | Initial checkpoint committed to GitHub. |
| 2026-12-01 | Published README, AGENTS.md, master blueprint, roadmap, open decisions, requirements matrix and 45-task CSV. Documentation baseline is ready for owner review; no application implementation tasks are complete. |
