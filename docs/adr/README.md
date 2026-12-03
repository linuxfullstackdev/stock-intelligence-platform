# Architecture Decision Records (ADRs)

**Jira task:** [SIP-15 — A2: Architecture decision records](https://linuxfullstackdev.atlassian.net/browse/SIP-15)  
**Phase:** `0 — Product discovery and repository governance`  
**Status:** `In Progress` (pending product-owner review and `SIP-15` PR approval)  
**Last updated:** 3 December 2026  
**Canonical scope & requirements:** [MASTER_BLUEPRINT.md](../../MASTER_BLUEPRINT.md), [REQUIREMENTS_MATRIX.md](../planning/REQUIREMENTS_MATRIX.md), [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md)

---

## ADR Index

| ADR | Title | Scope (`OPEN_DECISIONS.md` / `REQ-*`) | Target Status |
|---|---|---|---|
| [ADR-001](ADR-001-product-model-exchange-and-mvp-scope.md) | Product Model, Exchange Universe, Freshness & MVP Scope | `#1`, `#4`, `#7`, `#11`; `REQ-008`, `REQ-030`, `REQ-041`, `REQ-058`, `REQ-059`, `REQ-078`, `REQ-079`, `REQ-100`, `REQ-103` | Proposed for Owner Approval |
| [ADR-002](ADR-002-modular-monolith-and-application-stack.md) | Modular Monolith Boundaries, Application Stack & Charting | `#5`, `#8`; `REQ-030`, `REQ-076`, `REQ-082`, `REQ-083` | Proposed for Owner Approval |
| [ADR-003](ADR-003-storage-timeseries-jobs-search-and-vps-budget.md) | Storage, TimescaleDB, Celery/Redis, Elasticsearch & VPS Budget | `#5`, `#7`, `#12`; `REQ-067`, `REQ-076`, `REQ-077`, `REQ-084`, `REQ-096` | Proposed for Owner Approval |
| [ADR-004](ADR-004-data-licensing-financial-conventions-and-compliance.md) | Data Licensing, Financial Conventions, AI Policy, Alerts & Compliance | `#2`, `#3`, `#6`, `#9`, `#10`, `#13`, `#14`; `REQ-026`, `REQ-057`, `REQ-062`, `REQ-063`, `REQ-071`, `REQ-089`, `REQ-094`, `REQ-099`, `REQ-102`, `REQ-105` | Proposed for Owner Approval |

---

## Cross-Reference: Open Decisions & Task Gates (`REQ-101`)

This index reconciles the 14 items in [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md) with both the ADRs above and the informal gate labels used in [TASK_TRACKER.csv](../planning/TASK_TRACKER.csv):

| Open Decision (`OPEN_DECISIONS.md`) | Governing ADR | Downstream Gated Tasks (`TASK_TRACKER.csv`) | Remaining Pre-Implementation Action (if any) |
|---|---|---|---|
| `#1` Exchange coverage (`NSE` vs `NSE+BSE`) | [ADR-001](ADR-001-product-model-exchange-and-mvp-scope.md) | `C1`, `C2`, `E1`, `F1` | Owner sign-off on `ADR-001` (`SIP-15` review) |
| `#2` Market-data / fundamental / MF vendor(s) | [ADR-004](ADR-004-data-licensing-financial-conventions-and-compliance.md) | `C2` (`provider decision`), `D1`, `G1`, `J1` | Confirm exact personal/vendor API account(s) before live `C2` adapter integration |
| `#3` Licensing, caching, attribution & retention rights | [ADR-004](ADR-004-data-licensing-financial-conventions-and-compliance.md) | `C2`–`C5`, `G1` (`source licence decisions`), `J1`, `E3` exports | Record signed/accepted vendor T&Cs in `C2` `source_registry` |
| `#4` Freshness promise (`EOD` + `15-min` delayed intraday) | [ADR-001](ADR-001-product-model-exchange-and-mvp-scope.md) | `C2`, `C3`, `C5`, `E2`, `F1`, `F2` | Confirm delayed-intraday feed SLA/throttling in `C2` |
| `#5` Technology stack (`FastAPI`, `React/Vite`, `Postgres+Timescale`, `Celery/Redis`, `ES`) | [ADR-002](ADR-002-modular-monolith-and-application-stack.md), [ADR-003](ADR-003-storage-timeseries-jobs-search-and-vps-budget.md) | `B1`–`B4`, `K3` (`search ADR`) | Owner sign-off on `ADR-002` and `ADR-003` |
| `#6` Metric definitions, `TTM`, consolidated/standalone & `25+` MVP ratios | [ADR-004](ADR-004-data-licensing-financial-conventions-and-compliance.md) | `C4`, `D1`, `D2` (`metric definitions`), `D3`, `E1`–`E3`, `F2` (`indicator definitions`) | Lock formula sheet & known-answer fixtures in `D2`/`F2` |
| `#7` Historical depth (`10+ yr` EOD, `1–2 yr` `15-min` intraday) | [ADR-001](ADR-001-product-model-exchange-and-mvp-scope.md), [ADR-003](ADR-003-storage-timeseries-jobs-search-and-vps-budget.md) | `C3`, `I2` | Verify backfill coverage from selected vendor in `C2`/`C3` |
| `#8` Charting library & licence (`Lightweight Charts` + `Recharts`/`ECharts`) | [ADR-002](ADR-002-modular-monolith-and-application-stack.md) | `F3` | Owner sign-off on `ADR-002` |
| `#9` Portfolio cost basis (`FIFO`) & CSV/broker scope | [ADR-004](ADR-004-data-licensing-financial-conventions-and-compliance.md) | `H1` (`portfolio scope`), `H2`, `H3` | Confirm initial broker/RTA CSV schemas in `H1` |
| `#10` AI policy (BYOK + Ollama, per-request consent, token/cost caps) | [ADR-004](ADR-004-data-licensing-financial-conventions-and-compliance.md) | `J1`, `J2` (`AI provider/privacy decisions`), `J3`, `J4` | Set numeric `J4` citation/budget thresholds prior to `J2`/`J4` |
| `#11` Product model (`Personal-first`, SaaS-ready schema/auth) | [ADR-001](ADR-001-product-model-exchange-and-mvp-scope.md) | `B4`, `E4`, `H1`–`H3`, `L1`, `M3` | Owner sign-off on `ADR-001` |
| `#12` Hosting & budget (`Local Docker + ~$20–$40/mo VPS`) | [ADR-003](ADR-003-storage-timeseries-jobs-search-and-vps-budget.md) | `B2`, `M1`, `M2`, `M4` | Verify Docker memory caps match selected VPS SKU in `B2`/`M4` |
| `#13` Academy content rights & media hosting | [ADR-004](ADR-004-data-licensing-financial-conventions-and-compliance.md) | `K1` (`content licensing`), `K2`–`K4` | Keep original MDX/PDFs local + unlisted/external video embeds |
| `#14` Legal, SEBI & DPDP compliance review | [ADR-004](ADR-004-data-licensing-financial-conventions-and-compliance.md) | `M3`, `M4` (public multi-user launch gate) | Disclaimers/export/delete in `Phase 1–10`; formal legal sign-off before public SaaS launch |

---

## Supporting Phase 0 Test Strategy

- [TEST_STRATEGY.md](../planning/TEST_STRATEGY.md) — Phase 0 quality, fixture verification, negative security, UI 5-state/`WCAG 2.1 AA`, and performance/restore-drill verification strategy.
