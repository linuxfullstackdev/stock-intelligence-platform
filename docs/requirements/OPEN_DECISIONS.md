# Open Decisions

**Canonical register:** 14 product, data, architecture, operations, and compliance decisions ([ADR Index](../adr/README.md)).  
**Last updated:** 2026-12-27  

AI agents must not silently choose answers. The product owner selected directions for items `#1`–`#14` on `2026-12-03` and confirmed `ADR-001`–`ADR-004` as approved on `2026-12-27`. Items marked with vendor, licensing, formula or legal gates stay open until verified evidence is recorded.

1. **Exchange coverage:** NSE only for first release, or NSE + BSE?
2. **Market-data provider:** provider(s) for EOD, delayed/live/intraday, corporate actions, fundamentals, announcements/news and mutual-fund NAV.
3. **Licensing and use rights:** API terms, display, redistribution, caching, retention, attribution, rate limits and commercial-use restrictions.
4. **Freshness promise:** EOD, delayed or live data by module; what timestamps and stale states must be shown?
5. **Technology stack:** backend, frontend, relational/time-series storage, cache, background jobs, search, deployment and observability.
6. **Metric definitions:** ROE/ROCE, EV/EBITDA, TTM, growth periods, standalone/consolidated, restatements, null/zero behavior and rounding.
7. **Historical depth/granularity:** years of daily data and whether intraday history is required for screeners/backtests.
8. **Charting library:** capabilities, accessibility, licence and commercial-use terms.
9. **Portfolio MVP:** manual entry/CSV import, corporate actions, cash flows, broker integration (if any).
10. **AI policy:** providers/models, subscription vs API, user consent, private data sharing, budget, retention and fallback.
11. **Product model:** personal tool first or multi-user SaaS; tenancy and authorization requirements.
12. **Hosting budget:** monthly cost ceiling, expected users and growth assumptions.
13. **Academy content rights:** original/licensed content, video hosting and downloadable resources.
14. **Legal/compliance review:** applicable Indian market-data, privacy, consumer and financial-promotion requirements before public launch.

---

## Decision Register & ADR Status (`SIP-15` / `A2`)

| # | Decision Topic | Selected Direction (`2026-12-03` Owner Input) | Governing ADR | Status & Remaining Execution Gate |
|---:|---|---|---|---|
| 1 | Exchange coverage | `NSE`-first (equities, ETFs, indices) with ISIN multi-exchange schema ready for `BSE` | [ADR-001](../adr/ADR-001-product-model-exchange-and-mvp-scope.md) | Approved |
| 2 | Market-data / MF / fundamental vendors | Official public EOD/AMFI + personal broker/licensed APIs behind `ProviderAdapter`s (`SYNTHETIC` fixtures in dev/CI) | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Owner chose **Upstox** for daily and 15-minute prices on `2026-12-28`, with NSE end-of-day files as an option. **Still open:** owner's Upstox token and in-app approval, NSE terms, delisted securities, fundamentals and MF vendors |
| 3 | Licensing, caching & attribution rules | Strict `source_registry` enforcement (`PERSONAL_ONLY` vs commercial, zero scraping, zero redistribution) | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Approved direction; **vendor T&Cs verification gates `C2`–`C5`, `G1`, `J1`** |
| 4 | Freshness promise & intraday MVP | Both **`EOD` and `15-min` delayed intraday** in MVP (`freshness_tier` isolated; real-time ticks deferred) | [ADR-001](../adr/ADR-001-product-model-exchange-and-mvp-scope.md) | Approved direction; stored-price freshness limits approved `2026-12-28` (`docs/tasks/data-quality.md`); today's prices refreshed every 15 minutes, old after 30 minutes, approved `2026-12-29` (`docs/tasks/latest-prices.md`); limits for `E2`, `F1` and `G1` still open |
| 5 | Technology & time-series stack | `FastAPI` + `SQLAlchemy 2.0`, `React/Vite/TS`, `PostgreSQL 16 + TimescaleDB`, `Celery/Redis`, `Elasticsearch 8` always-on in Docker | [ADR-002](../adr/ADR-002-modular-monolith-and-application-stack.md), [ADR-003](../adr/ADR-003-storage-timeseries-jobs-search-and-vps-budget.md) | Approved |
| 6 | Financial & indicator definitions | Consolidated-first (explicit Standalone fallback/toggle), `TTM` = 4Q, split+bonus adjusted default, `25+` ratio suite in Phase 3 | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Approved direction; detailed formula fixtures finalized in `D2`/`F2` |
| 7 | Historical depth & granularity | `10+ years` EOD daily history (incl. delisted where available) + `1–2 years` `15-min` intraday bars | [ADR-001](../adr/ADR-001-product-model-exchange-and-mvp-scope.md), [ADR-003](../adr/ADR-003-storage-timeseries-jobs-search-and-vps-budget.md) | Approved direction; backfill depth verified against `C2` vendor limits |
| 8 | Charting library & licence | `TradingView Lightweight Charts` (Apache 2.0) + `Recharts`/`Apache ECharts` (Apache 2.0) | [ADR-002](../adr/ADR-002-modular-monolith-and-application-stack.md) | Approved |
| 9 | Portfolio MVP & lot accounting | `FIFO` lot matching (Avg Cost ref), manual + broker/RTA CSV import templates in Phase 6; defer live broker OAuth | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Approved direction; CSV schemas confirmed in `H1` |
| 10 | AI policy, BYOK & privacy | Pluggable BYOK/owner keys (`OpenAI`/`Anthropic`/`Gemini`) + local `Ollama`; hard token/cost caps; Portfolio/Journal excluded unless both the account-wide setting and per-request opt-in are on | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Approved direction; numeric `J4` citation/budget thresholds set in `J1`/`J4` |
| 11 | Product model & tenancy | Personal-first deployment with `user_id` isolation & RBAC ready for future multi-user SaaS | [ADR-001](../adr/ADR-001-product-model-exchange-and-mvp-scope.md) | Approved |
| 12 | Hosting & monthly budget | Local Docker first + single-VPS deployment option (`~$20–$40/mo`, `8 GB RAM` target cap profile) | [ADR-003](../adr/ADR-003-storage-timeseries-jobs-search-and-vps-budget.md) | Approved |
| 13 | Academy content & video rights | Original authored MDX/quizzes/guides locally + external video embeds (no VPS transcoding) | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Approved |
| 14 | Legal / SEBI / DPDP review | Research disclaimers, attribution & export/delete in Phases 1–10; formal legal sign-off gates any multi-user/public launch (`Phase 10` / `M4`) | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Approved direction; **formal sign-off gates `M4` public SaaS launch** |

## Decision process
For each decision, maintain an ADR in [docs/adr/](../adr/README.md) with context, options, costs/risks, recommendation, owner approval, and date. Link the ADR from the relevant task and update this register. Dependent implementation tasks remain gated until the required decision and external licence/legal prerequisites are recorded.
