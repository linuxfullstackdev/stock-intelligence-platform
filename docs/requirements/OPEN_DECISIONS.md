# Open Decisions

**Canonical register:** 14 product, data, architecture, operations, and compliance decisions ([ADR Index](../adr/README.md)).  
**Last updated:** 3 December 2026  

These questions require product-owner approval. AI agents must not silently choose answers. On `2026-12-03`, the product owner selected candidate directions across items `#1`–`#14` during interactive review; formal Phase 0 **ADRs (`ADR-001`–`ADR-004`)** are queued under **`SIP-15` (`A2`)** for PR acceptance, and items marked with external vendor/legal gates remain open until signed/verified evidence is recorded.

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
| 1 | Exchange coverage | `NSE`-first (equities, ETFs, indices) with ISIN multi-exchange schema ready for `BSE` | [ADR-001](../adr/ADR-001-product-model-exchange-and-mvp-scope.md) | Proposed in `SIP-15` PR (pending `A2` sign-off) |
| 2 | Market-data / MF / fundamental vendors | Official public EOD/AMFI + personal broker/licensed APIs behind `ProviderAdapter`s (`SYNTHETIC` fixtures in dev/CI) | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Proposed in `SIP-15`; **live vendor selection & API credentials gate `C2`** |
| 3 | Licensing, caching & attribution rules | Strict `source_registry` enforcement (`PERSONAL_ONLY` vs commercial, zero scraping, zero redistribution) | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Proposed in `SIP-15`; **vendor T&Cs verification gates `C2`–`C5`, `G1`, `J1`** |
| 4 | Freshness promise & intraday MVP | Both **`EOD` and `15-min` delayed intraday** in MVP (`freshness_tier` isolated; real-time ticks deferred) | [ADR-001](../adr/ADR-001-product-model-exchange-and-mvp-scope.md) | Proposed in `SIP-15`; delayed intraday SLA confirmed per `C2` vendor |
| 5 | Technology & time-series stack | `FastAPI` + `SQLAlchemy 2.0`, `React/Vite/TS`, `PostgreSQL 16 + TimescaleDB`, `Celery/Redis`, `Elasticsearch 8` always-on in Docker | [ADR-002](../adr/ADR-002-modular-monolith-and-application-stack.md), [ADR-003](../adr/ADR-003-storage-timeseries-jobs-search-and-vps-budget.md) | Proposed in `SIP-15` PR (pending `A2` sign-off; unblocks `B1`–`B4`) |
| 6 | Financial & indicator definitions | Consolidated-first (explicit Standalone fallback/toggle), `TTM` = 4Q, split+bonus adjusted default, `25+` ratio suite in Phase 3 | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Proposed in `SIP-15`; detailed formula fixtures finalized in `D2`/`F2` |
| 7 | Historical depth & granularity | `10+ years` EOD daily history (incl. delisted where available) + `1–2 years` `15-min` intraday bars | [ADR-001](../adr/ADR-001-product-model-exchange-and-mvp-scope.md), [ADR-003](../adr/ADR-003-storage-timeseries-jobs-search-and-vps-budget.md) | Proposed in `SIP-15`; backfill depth verified against `C2` vendor limits |
| 8 | Charting library & licence | `TradingView Lightweight Charts` (Apache 2.0) + `Recharts`/`Apache ECharts` (Apache 2.0) | [ADR-002](../adr/ADR-002-modular-monolith-and-application-stack.md) | Proposed in `SIP-15` PR (pending `A2` sign-off) |
| 9 | Portfolio MVP & lot accounting | `FIFO` lot matching (Avg Cost ref), manual + broker/RTA CSV import templates in Phase 6; defer live broker OAuth | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Proposed in `SIP-15` PR; CSV schemas confirmed in `H1` |
| 10 | AI policy, BYOK & privacy | Pluggable BYOK/owner keys (`OpenAI`/`Anthropic`/`Gemini`) + local `Ollama`; hard token/cost caps; Portfolio/Journal excluded without per-request opt-in | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Proposed in `SIP-15`; numeric `J4` citation/budget thresholds set in `J1`/`J4` |
| 11 | Product model & tenancy | Personal-first deployment with `user_id` isolation & RBAC ready for future multi-user SaaS | [ADR-001](../adr/ADR-001-product-model-exchange-and-mvp-scope.md) | Proposed in `SIP-15` PR (pending `A2` sign-off) |
| 12 | Hosting & monthly budget | Local Docker first + single-VPS deployment option (`~$20–$40/mo`, `8 GB RAM` target cap profile) | [ADR-003](../adr/ADR-003-storage-timeseries-jobs-search-and-vps-budget.md) | Proposed in `SIP-15` PR (pending `A2` sign-off) |
| 13 | Academy content & video rights | Original authored MDX/quizzes/guides locally + external video embeds (no VPS transcoding) | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Proposed in `SIP-15` PR (pending `A2` sign-off) |
| 14 | Legal / SEBI / DPDP review | Research disclaimers, attribution & export/delete in Phases 1–10; formal legal sign-off gates any multi-user/public launch (`Phase 10` / `M4`) | [ADR-004](../adr/ADR-004-data-licensing-financial-conventions-and-compliance.md) | Proposed in `SIP-15`; **formal sign-off gates `M4` public SaaS launch** |

## Decision process
For each decision, maintain an ADR in [docs/adr/](../adr/README.md) with context, options, costs/risks, recommendation, owner approval, and date. Link the ADR from the relevant task and update this register. Dependent implementation tasks remain gated until the required decision and external licence/legal prerequisites are recorded.
