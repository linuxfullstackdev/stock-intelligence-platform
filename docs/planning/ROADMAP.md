# Delivery Roadmap

The platform is delivered in gated phases. A later phase may be prepared in parallel, but implementation must not bypass unresolved data, licensing, architecture or security decisions.

| Phase | Outcome | Exit gate |
|---:|---|---|
| 0 | Product discovery and repository governance | MVP scope, requirements matrix, data feasibility, ADRs, test strategy and project workflow approved |
| 1 | Platform foundation and instrument master | Reproducible development environment, CI, authentication design and validated instrument identity |
| 2 | Market data and company fundamentals | Licensed provider, ingestion pipeline, data-quality/freshness monitoring and formula validation |
| 3 | Stock Screener MVP | Safe filter DSL/compiler, explainable results, saved screens and known-answer tests |
| 4 | Technical analysis and company research | Validated indicator library, chart UI, company detail and sourced research views |
| 5 | Mutual Fund Screener | Correct scheme/plan/option identity, NAV history, return analytics and comparison |
| 6 | Portfolio | Auditable transaction ledger, reconciled holdings, P&L and cash-flow-aware returns |
| 7 | Trading Lab | Reproducible backtests, realistic costs, point-in-time data and no-look-ahead validation |
| 8 | AI Research | Evidence-backed outputs, provider abstraction, privacy controls and evaluation tests |
| 9 | Academy and Trade Journal | LMS content/progress/quizzes/bookmarks/Elasticsearch search and private trade journaling |
| 10 | Hardening and release | Security, accessibility, performance, observability, backup/restore and release sign-off |

## MVP direction
Recommended initial MVP: instrument master, approved EOD market data, a limited verified fundamental metric set, value/quality and swing-momentum screen templates, custom filters, results table, saved screens, stock detail and watchlists. Intraday/live feeds require explicit licensed-data feasibility. Mutual funds, portfolio, Trading Lab, AI Research, Academy and Trade Journal remain committed product scope for subsequent phases.

## Phase governance
- Every phase has task-level acceptance criteria and evidence.
- Do not advance through a gate on an AI agent's assertion alone.
- Record deviations and architectural choices as ADRs.
- Keep CHECKPOINT.md and TASK_TRACKER.csv synchronized.
