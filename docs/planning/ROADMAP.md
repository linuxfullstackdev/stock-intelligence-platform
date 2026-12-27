# Delivery Roadmap

The platform is delivered in gated phases. A later phase may be prepared in parallel, but implementation must not bypass unresolved data, licensing, architecture or security decisions.

| Phase | Outcome | Exit gate |
|---:|---|---|
| 0 | Product discovery and repository governance | MVP scope, requirements matrix, data feasibility, ADRs, test strategy and project workflow approved |
| 1 | Platform foundation | Reproducible development environment, CI and authentication |
| 2 | Market data and company fundamentals | Validated instrument identity, licensed provider, ingestion pipeline, data-quality/freshness monitoring and formula validation |
| 3 | Stock Screener MVP | Safe filter DSL/compiler, explainable results, saved screens and known-answer tests |
| 4 | Technical analysis and company research | Validated indicator library, chart UI, company detail and sourced research views |
| 5 | Mutual Fund Screener | Correct scheme/plan/option identity, NAV history, return analytics and comparison |
| 6 | Portfolio | Auditable transaction ledger, reconciled holdings, P&L and cash-flow-aware returns |
| 7 | Trading Lab | Reproducible backtests, realistic costs, point-in-time data and no-look-ahead validation |
| 8 | AI Research | Evidence-backed outputs, provider abstraction, privacy controls and evaluation tests |
| 9 | Academy and Trade Journal | LMS content/progress/quizzes/bookmarks/Elasticsearch search and private trade journaling |
| 10 | Hardening and release | Security, accessibility, performance, observability, backup/restore and release sign-off |

## MVP direction
Initial MVP (approved in ADR-001): instrument master, approved EOD and 15-minute delayed market data, the 25+ verified fundamental metric suite, value/quality and swing-momentum screen templates, custom filters, results table, saved screens, stock detail and watchlists. Delayed feeds need an approved vendor (C2); real-time feeds are deferred. Mutual funds, portfolio, Trading Lab, AI Research, Academy and Trade Journal remain committed product scope for subsequent phases.

## Phase governance
- Every phase has task-level acceptance criteria and evidence.
- Do not advance through a gate on an AI agent's assertion alone.
- Record deviations and architectural choices as ADRs.
- Keep CHECKPOINT.md and TASK_TRACKER.csv synchronized.
