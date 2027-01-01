# Product Requirements Matrix — Stock Intelligence Platform

**Jira task:** [SIP-14 — A1: Product requirements baseline](https://linuxfullstackdev.atlassian.net/browse/SIP-14)  
**Status:** `In Progress` (awaiting product-owner review and approval; **do not mark `Done` until reviewed and accepted**)  
**Last updated:** 3 December 2026  
**Canonical product baseline:** [MASTER_BLUEPRINT.md](../../MASTER_BLUEPRINT.md)  
**Open decisions register:** [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md)  
**Initial summary matrix:** [requirements-matrix.md](../requirements/requirements-matrix.md)  
**Delivery roadmap:** [ROADMAP.md](ROADMAP.md)

---

## Classification Rules

- **Agreed:** Explicitly established product direction, core capability, or non-negotiable engineering/safety control in [MASTER_BLUEPRINT.md](../../MASTER_BLUEPRINT.md), [AGENTS.md](../../AGENTS.md), or [requirements-matrix.md](../requirements/requirements-matrix.md). Preserved without narrowing.
- **Proposed:** Recommended implementation approach, candidate feature/metric/indicator list, phased MVP recommendation, or newly identified baseline requirement proposed to close a documented gap. Requires product-owner validation.
- **Open Decision:** Unresolved product, data, licensing, methodology, architecture, budget, or legal/compliance choice requiring explicit product-owner decision (and ADR where applicable). Never settled by agents.

---

## Summary Counts

| Classification | Count | Notes |
|---|---:|---|
| **Agreed** | 48 | Preserved product scope, 6 main modules, platform-wide provenance/financial/security rules |
| **Proposed** | 37 | MVP sequencing, candidate filter/indicator sets, proposed baseline & gap-closure requirements |
| **Open Decision** | 21 | Unresolved decisions from `OPEN_DECISIONS.md`, `MASTER_BLUEPRINT.md` Sec 9, and surfaced gaps |
| **Total** | **106** | Spanning all 20 required product and engineering areas |

---

## Requirements Matrix (Areas 1–20)

### 1. Product vision and objectives

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-001 | Product vision and objectives | Build a modular research and decision-support platform for Indian equities and mutual funds, not a black-box trading adviser; users make all final investment decisions. | Agreed | `MASTER_BLUEPRINT.md` Sec 0–1; `README.md` | Product copy, UI workflows, and API responses avoid buy/sell advice or opaque ratings; disclaimers and calculation traceability verified. | None |
| REQ-002 | Product vision and objectives | Every metric, screen result, technical signal, and AI conclusion must be traceable to source data, formula/methodology, and timestamps. | Agreed | `MASTER_BLUEPRINT.md` Sec 0; `AGENTS.md` | Clicking/inspecting any displayed metric, screen match, or AI claim surfaces source, formula version, and as-of timestamp. | Depends on `D2` formula registry & `C2`/`C3` provenance metadata |
| REQ-003 | Product vision and objectives | Combine discovery, screening, fundamental/technical research, backtesting/practice, portfolio monitoring, learning (LMS), and trade journaling in one modular application. | Agreed | `MASTER_BLUEPRINT.md` Sec 1; `README.md` | Navigation and domain boundaries support all committed modules across phased delivery without deleting deferred capabilities. | Phased via `ROADMAP.md` |
| REQ-004 | Product vision and objectives | Explicitly exclude brokerage order execution, asset custody, storing broker credentials, autonomous trading, and guaranteed-return claims unless separately approved. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.3 | Threat model, schema review, and UI/API audit confirm no broker-credential storage, order routing, or return promises exist. | `OPEN_DECISIONS.md` #9 (future broker import/integration) |
| REQ-005 | Product vision and objectives | Exclude personalized regulated investment advice, unlicensed data redistribution, and scraping that violates provider terms. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.3; `AGENTS.md` | Source registry documents licence terms for every feed; legal/compliance review completed prior to public launch. | `OPEN_DECISIONS.md` #2, #3, #14 |

### 2. Target users and use cases

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-006 | Target users and use cases | Support core user personas: individual equity investors, swing/intraday traders, mutual-fund investors, learners, content authors, and platform administrators. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.2 | User stories and RBAC/role matrix map each persona to permitted capabilities across Phases 1–10. | `OPEN_DECISIONS.md` #11 (personal tool vs multi-user SaaS) |
| REQ-007 | Target users and use cases | Support persona-specific workflows: multi-factor stock screening, company deep-dives, mutual-fund comparison, portfolio tracking, strategy backtesting, cited AI research, structured learning, and post-trade review. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.1–1.2, 3.1–3.10 | End-to-end acceptance scenarios verified per module as each phase is delivered. | Phased across `B1`–`L2` |
| REQ-008 | Target users and use cases | Decide whether the initial product operates as a single-user/personal tool first or a multi-user SaaS platform with public registration. | Open Decision | `OPEN_DECISIONS.md` #11; `MASTER_BLUEPRINT.md` Sec 9 #11 | Product-owner decision recorded in `OPEN_DECISIONS.md` / ADR before `B4` authentication/tenancy design. | Gates `B4`, `E4`, `H1`–`H3`, `L1`, `M3` |

### 3. Main navigation and product modules

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-009 | Main navigation and product modules | Provide six top-level navigation areas as committed product scope: (1) Academy (LMS), (2) Stock Screener, (3) Trading Lab, (4) Portfolio, (5) AI Research, and (6) Trade Journal. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.1; `README.md`; `requirements-matrix.md` `PRD-001` | Top-level application navigation includes all committed modules as delivered across phases; deferred modules are not dropped from roadmap. | Phased delivery (`Phase 3`–`Phase 9`) |
| REQ-010 | Main navigation and product modules | Provide supporting capabilities integrated across the six main areas: Company/Stock Detail, Fundamental Research, Technical Analysis, Mutual Fund Screener, User Accounts, and Admin/Operations. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.1, 3.2–3.5, 3.11 | Cross-links work seamlessly (e.g., screener row -> company detail -> journal/AI research; portfolio holding -> company detail). | Phased across `B1`–`M1` |

### 4. Stock Screener

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-011 | Stock Screener | Support fundamental, technical, combined, and watchlist-based screening with custom filters and saved screens. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.1, 3.1; `requirements-matrix.md` `PRD-003` | Users can compose custom filters, run screens, inspect results, and save/manage screens with automated API and UI tests. | Depends on `C1`–`C3`, `D1`–`D3`, `E1`–`E4` |
| REQ-012 | Stock Screener | Provide editable starter screener families (value/long-term, quality/growth, dividend, momentum/trend swing, breakout/consolidation, pullback/mean reversion, intraday liquidity/volatility/range, watchlist screens) clearly framed as templates, not investment recommendations. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.1 | Template catalogue reviewed for non-advisory wording; users can clone and edit template filters without altering source templates. | Intraday templates gated on `OPEN_DECISIONS.md` #3, #8 |
| REQ-013 | Stock Screener | Support universe filters: exchange, index membership, sector/industry, instrument type, watchlist, and market-cap band. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.1 | Filter schema (`E1`) and query compiler tests verify each universe dimension returns accurate, deterministic subsets. | `OPEN_DECISIONS.md` #1 (NSE vs NSE+BSE) |
| REQ-014 | Stock Screener | Support candidate fundamental filters (market cap, revenue, revenue growth, operating profit/margin, net profit, EPS/EPS growth, ROE, ROCE, debt/equity, interest coverage, cash flow, book value, P/E, P/B, EV/EBITDA, dividend yield) and technical filters (price/returns, volume/avg/relative volume, SMA/EMA, RSI, MACD, ATR, Bollinger Bands, ADX, 52-week high/low distance, volatility, trend state, and VWAP where intraday data is licensed). | Proposed | `MASTER_BLUEPRINT.md` Sec 3.1 | Final MVP vs post-MVP filter field registry approved alongside `D2` metric definitions and `F2` indicator definitions. | `OPEN_DECISIONS.md` #2, #3, #6, #8 |
| REQ-015 | Stock Screener | Support typed filter operators (equals/not-equals, greater/less, between, percentage change, rank/percentile, cross-over/cross-under where meaningful) with explicit AND/OR groups and nested conditions. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.1 | DSL parser and execution tests verify nested AND/OR precedence, type validation, and operator rejection for incompatible field types. | `E1` Filter DSL |
| REQ-016 | Stock Screener | Treat missing/null values explicitly in filter evaluation; missing values must never silently coerce to zero. | Agreed | `MASTER_BLUEPRINT.md` Sec 3.1; `AGENTS.md` | Unit/integration tests prove null metrics fail numeric comparisons unless explicitly queried as missing, and results explain missing fields. | `D2` null rules |
| REQ-017 | Stock Screener | Display screener results with symbol, company, exchange, price/change, market cap, sector, requested metrics, match explanation, and data timestamp; support configurable columns, sorting, pagination/virtualization, search, licensed export, and drill-down. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.1 | UI and API tests verify sorting, pagination, column configuration, match-reason inspection, and export entitlement checks. | `OPEN_DECISIONS.md` #3 (export/redistribution rights) |
| REQ-018 | Stock Screener | Implement a typed filter DSL with allowlisted fields/operators compiled safely to parameterized queries, enforcing query limits/timeouts, versioned screen definitions, and formula versions; never construct arbitrary SQL from user input. | Agreed | `MASTER_BLUEPRINT.md` Sec 3.1; `AGENTS.md` | Negative security tests reject SQL injection payloads, unknown fields, and unbounded queries; AST/compiler tests pass. | `E1`, `E2` |
| REQ-019 | Stock Screener | Support private saved screens (clone, rename, tag, organize) and later-stage enter/exit screen alerts with frequency limits, throttling, trigger logic, observed timestamp, and freshness checks. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.1 | Authorization tests verify private screen isolation (`E4`); alert deduplication, throttling, and user-consent tests pass (`E5`). | `B4`, `E4`, `E5`; gap: alert delivery channels unspecified |

### 5. Company and stock detail

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-020 | Company and stock detail | Display authoritative company identity (name, symbols, ISIN, exchange, sector, industry, listing status) backed by stable internal instrument IDs. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.1, 3.2 | Company detail page resolves by stable instrument ID across symbol/name changes and displays ISIN, exchange, and listing state. | `C1` Instrument master; `OPEN_DECISIONS.md` #1 |
| REQ-021 | Company and stock detail | Present price charts with selectable timeframe and visible adjustment basis (adjusted vs unadjusted), alongside data freshness/as-of timestamps. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.2, 3.2 | Chart displays adjustment methodology, timeframe, and as-of timestamp; switching basis updates series consistently. | `C4`, `F3`; `OPEN_DECISIONS.md` #8 (charting library) |
| REQ-022 | Company and stock detail | Present income statement, balance sheet, cash flow, quarterly/annual history, consolidated/standalone toggle, valuation/ratio history, peers, shareholding/corporate actions (where licensed), permitted filings/news/announcements with timestamps, technical overlays, notes, watchlists, and links to AI Research and Trade Journal. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.2 | `F1` API/UI integration tests verify period/consolidation toggles, peer comparisons, source timestamps, and licensed-data gating. | `OPEN_DECISIONS.md` #2, #3, #6 |

### 6. Fundamental research

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-023 | Fundamental research | Normalize financial statements (income, balance sheet, cash flow) in a dedicated domain layer, preserving standalone/consolidated, quarterly/annual, reported/derived, and restatement lineage. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.3, 3.3, 4 | Ingestion and domain tests verify restatements do not overwrite prior as-reported lineage and period labels remain unambiguous. | `D1`; `OPEN_DECISIONS.md` #6 |
| REQ-024 | Fundamental research | Maintain a versioned formula dictionary/registry specifying numerator, denominator, units, period convention, adjustment basis, null/zero handling, and source lineage; verify against independent fixtures. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.3, 3.3, 4; `AGENTS.md` | Formula registry (`D2`) exposes versioned definitions and passes hand-calculated fixtures (negatives, zero denominators, nulls). | `OPEN_DECISIONS.md` #6 |
| REQ-025 | Fundamental research | Support quality, growth, leverage, liquidity, profitability, cash conversion, and valuation comparisons across periods and peers, exposing outliers, missing inputs, and methodology/weights for any configurable score (no opaque buy/sell ratings). | Proposed | `MASTER_BLUEPRINT.md` Sec 3.3 | Peer/historical views display missing-input explanations and transparent score weights; no opaque rating labels appear. | `D3`, `OPEN_DECISIONS.md` #6 |
| REQ-026 | Fundamental research | Define exact canonical formulas and conventions for ROE, ROCE, EV/EBITDA, TTM aggregation, growth periods, consolidated vs standalone precedence, restatement handling, rounding, and null/zero behavior. | Open Decision | `OPEN_DECISIONS.md` #6; `MASTER_BLUEPRINT.md` Sec 9 #6; `requirements-matrix.md` `PRD-004` | Approved formula specification documented before `D2` implementation and verified with independent formula-validation fixtures. | Gates `D2`, `D3`, `E1`, `E2` |

### 7. Technical analysis

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-027 | Technical analysis | Document every technical indicator's formula, period parameters, warm-up window, and missing-data behavior, and verify outputs against independent fixtures. | Agreed | `MASTER_BLUEPRINT.md` Sec 3.4 | `F2` fixture test suite verifies warm-up bars return explicit null/insufficient-data state and match reference calculations. | `C3`, `C4` |
| REQ-028 | Technical analysis | Prevent indicator calculation across unadjusted split/bonus boundaries without corporate-action adjustment handling. | Agreed | `MASTER_BLUEPRINT.md` Sec 3.4 | Regression test with a synthetic split/bonus event fails if unadjusted discontinuity corrupts indicator values. | `C4` |
| REQ-029 | Technical analysis | Support initial candidate indicator set: SMA, EMA, RSI, MACD, Bollinger Bands, ATR, ADX, volume averages, relative volume, VWAP (intraday only), returns, and rolling highs/lows, plus chart overlays, annotations, and signal/rule composition distinct from raw indicator values. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.4; `requirements-matrix.md` `PRD-005` | Approved indicator specification implemented in `F2`; chart UI (`F3`) and rule builder (`F4`) distinguish raw values from boolean/signal triggers. | `OPEN_DECISIONS.md` #7, #8 |
| REQ-030 | Technical analysis | Select the charting library, verify commercial/open-source licence compatibility, and determine intraday data availability for VWAP/intraday indicators. | Open Decision | `OPEN_DECISIONS.md` #4, #8, #12; `MASTER_BLUEPRINT.md` Sec 9 #5, #8 | Charting ADR and intraday feasibility decision approved by product owner before `F3` and intraday indicator work. | Gates `F3`, intraday indicators |

### 8. Mutual Fund Screener

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-031 | Mutual Fund Screener | Provide mutual-fund discovery, screening, NAV analytics, and comparison as committed product scope. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.1, 3.5, 7; `requirements-matrix.md` `PRD-006` | `G1`–`G3` deliverables verified in Phase 5 without dropping scope from roadmap. | `OPEN_DECISIONS.md` #2, #3 |
| REQ-032 | Mutual Fund Screener | Preserve distinct scheme, plan (Direct vs Regular), and option (Growth vs IDCW) identities; never merge returns or NAV observations across plans/options. | Agreed | `MASTER_BLUEPRINT.md` Sec 3.5 | Master schema and tests (`G1`) enforce unique identity per scheme/plan/option and reject mixed-plan comparisons. | `G1` |
| REQ-033 | Mutual Fund Screener | Support filtering by AMC, category/subcategory, direct/regular, growth/IDCW, benchmark, risk, expense ratio, AUM, returns, and inception date; compute consistent horizon/rolling returns, drawdown, volatility, and risk-adjusted metrics; show portfolio overlap/holdings only when licensed and complete; disclose calculator assumptions and NAV date/source caveats without implying future returns. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.5 | Like-for-like comparison tests (`G2`, `G3`), date-convention fixtures, and disclosure/caveat UI checks pass. | `OPEN_DECISIONS.md` #2, #3; gap: TRI vs PRI benchmark & NAV holiday rules |

### 9. Portfolio

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-034 | Portfolio | Provide portfolio management (accounts, holdings, cash, transactions, allocation, P&L, returns, risk, and watchlists) as committed product scope. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.1, 3.6, 7; `requirements-matrix.md` `PRD-007` | Phase 6 (`H1`–`H3`) implements reconciled ledger, analytics, and privacy controls. | `B4`, `C1`, `OPEN_DECISIONS.md` #9 |
| REQ-035 | Portfolio | Model an auditable transaction ledger supporting buy, sell, dividend, split, bonus, rights, fees/taxes, and audited corrections/transfers; calculate average cost, realized/unrealized P&L, market value, allocation, sector concentration, benchmark comparison, and XIRR/cash-flow-aware returns with documented corporate-action/dividend/charges treatment. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.6 | Ledger reconciliation tests (`H1`) and XIRR/P&L hand-calculated fixtures (`H2`) pass across splits, bonuses, dividends, and partial exits. | Gap: lot-matching cost basis (FIFO vs weighted avg) |
| REQ-036 | Portfolio | Enforce user isolation, privacy, export, and deletion controls for portfolio data, starting with manual entry and CSV import first. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.5, 3.6, 7; `AGENTS.md` | Cross-user authorization tests fail closed (`403`/`404`); export and deletion workflows verified (`H3`); no broker credentials stored. | `B4`, `OPEN_DECISIONS.md` #9 |
| REQ-037 | Portfolio | Decide initial CSV import formats/broker templates and whether any read-only broker integration will be scoped later (and under what security/provider review). | Open Decision | `OPEN_DECISIONS.md` #9; `MASTER_BLUEPRINT.md` Sec 9 #9 | Product-owner decision recorded for CSV import schema scope and any future broker-integration authorization. | Gates `H1` |

### 10. Trading Lab and backtesting

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-038 | Trading Lab and backtesting | Provide versioned strategy definitions, historical backtesting, and performance analysis (with paper trading potentially following; no initial broker execution) as committed product scope. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.1, 3.7, 7; `requirements-matrix.md` `PRD-008` | Phase 7 (`I1`–`I4`) delivers reproducible backtests linked to strategy version, dataset snapshot, and engine version. | `C3`, `C4`, `F2` |
| REQ-039 | Trading Lab and backtesting | Prevent look-ahead bias and survivorship bias in all backtests using point-in-time historical datasets. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.3, 3.7; `AGENTS.md`; `requirements-matrix.md` `PRD-012` | Automated anti-leakage tests verify future bars/restated fundamentals are inaccessible at decision timestamp `t`, and delisted symbols are included where available. | `C1`, `C3`, `D1`; `OPEN_DECISIONS.md` #7 |
| REQ-040 | Trading Lab and backtesting | Model brokerage, taxes/fees, slippage, spread, liquidity, and missing/rejected bars where data supports them; report total/annualized return, CAGR, drawdown, win rate, payoff, profit factor, expectancy, exposure, turnover, trade count, and benchmark comparison; support train/validation/test or walk-forward analysis with overfitting warnings. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.7 | Known-answer backtest metric fixtures (`I3`) and walk-forward/overfit warnings (`I4`) pass; cost assumptions displayed on every run. | `I1`–`I4`; `OPEN_DECISIONS.md` #7 |
| REQ-041 | Trading Lab and backtesting | Determine required historical depth and granularity (years of daily data and whether intraday bars are required for backtests). | Open Decision | `OPEN_DECISIONS.md` #7; `MASTER_BLUEPRINT.md` Sec 9 #7 | Data-depth and granularity specification approved based on vendor licensing and cost. | Gates `C3`, `I2` |

### 11. AI Research

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-042 | AI Research | Provide user-triggered evidence-backed company analysis, peer comparison, earnings/filing summaries, risk checklists, and Q&A over permitted sources as committed product scope. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.1, 3.8, 7; `requirements-matrix.md` `PRD-009` | Phase 8 (`J1`–`J4`) delivers cited reports over approved/permitted evidence sources. | `J1`–`J4`; `OPEN_DECISIONS.md` #2, #10 |
| REQ-043 | AI Research | Deterministic domain functions must perform all numeric calculations; LLMs may only explain deterministic outputs and cite retrieved evidence (title, URL/document, date, excerpt/page, retrieval timestamp); never invent data, statements, ratings, or citations. | Agreed | `MASTER_BLUEPRINT.md` Sec 3.8; `AGENTS.md` | Evaluation tests (`J4`) verify numeric claims match deterministic outputs and every factual citation resolves to an evidence record in `J1`. | `J1`, `J3`, `J4` |
| REQ-044 | AI Research | Separate sourced facts, deterministic calculations, AI interpretation, and unknowns; record provider/model/version, prompt version, context references, and generation timestamp on every output. | Agreed | `MASTER_BLUEPRINT.md` Sec 3.8 | Schema and output rendering clearly distinguish facts/calculations/interpretation/unknowns and persist model/prompt provenance. | `J2`, `J3` |
| REQ-045 | AI Research | Do not send private portfolio or trade-journal data to any AI provider without explicit user consent and a documented policy; defend against prompt injection in retrieved documents/web pages. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.5, 3.8; `AGENTS.md` | Privacy-leakage tests (`J4`) confirm private data is blocked when consent is absent; prompt-injection test suite passes. | `OPEN_DECISIONS.md` #10 |
| REQ-046 | AI Research | Decide AI provider(s), subscription vs API billing model, user BYOK vs platform-managed access, data-sharing consent policy, fallback behavior, and budget limits. | Open Decision | `OPEN_DECISIONS.md` #10; `MASTER_BLUEPRINT.md` Sec 8, 9 #10 | Product-owner AI policy and budget decision approved before `J2` provider abstraction is finalized. | Gates `J2`–`J4` |

### 12. Academy / LMS

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-047 | Academy / LMS | Provide structured learning paths, courses/modules/lessons hierarchy, interactive quizzes, progress tracking (enrollment, completion, attempts/scores, time, last position), bookmarks, personal notes, and Elasticsearch full-text search across permitted course content. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.1, 3.10; `requirements-matrix.md` `PRD-002` | Phase 9 (`K1`–`K4`) verifies hierarchy, progress persistence, quiz scoring, bookmarks/notes isolation, and Elasticsearch indexing/search. | `K1`–`K4`, Search ADR |
| REQ-048 | Academy / LMS | Support text, images, video embeds, downloads, and interactive quizzes; provide author workflow (draft, review, publish, archive, version) for learner, author/editor, and administrator roles, plus re-indexing and graceful fallback if search is unavailable. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.10 | Role/permission tests verify draft content is hidden from learners; simulated search outage triggers defined fallback without crashing LMS navigation. | `B4`, `K1`, `K3`; gap: fallback behavior & upload limits |
| REQ-049 | Academy / LMS | Decide Academy content ownership/licensing rights, video hosting approach, and downloadable-resource rights. | Open Decision | `OPEN_DECISIONS.md` #13; `MASTER_BLUEPRINT.md` Sec 9 #12 | Content rights and video hosting policy approved before `K1` content ingestion/authoring launch. | Gates `K1`, `K3` |

### 13. Trade Journal

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-050 | Trade Journal | Provide trade journaling covering thesis, instrument, direction, setup, entry/exit, stop, target, size, costs, result, attachments/screenshots, pre-trade checklist, confidence, planned/actual risk, post-trade behavioural review/tags/lessons, and links to Trading Lab strategies and Portfolio transactions where possible. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.1, 3.9; `requirements-matrix.md` `PRD-010` | `L1` CRUD/attachment tests and cross-entity links to `H1`/`I1` verified where applicable. | `B4`, `C1`, `L1` |
| REQ-051 | Trade Journal | Analyze journal entries by setup, time, instrument, holding period, win/loss, risk/reward, and rule adherence; keep entries private by default with retention, export, and delete controls. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.9 | `L2` analytics match hand-calculated fixtures; authorization tests enforce default privacy; export/delete verified. | `L1`, `L2`, `H2`; gap: attachment format/size limits |

### 14. User accounts and administration

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-052 | User accounts and administration | Provide user registration/profile/preferences and role/permission management (learner, author/editor, investor/trader, administrator) as supporting platform capability. | Agreed | `MASTER_BLUEPRINT.md` Sec 1.1, 1.2, 3.11 | Role matrix and auth tests (`B4`) verify least-privilege access across user, author, and admin endpoints. | `OPEN_DECISIONS.md` #11 |
| REQ-053 | User accounts and administration | Provide admin data-source registry and ingestion-health views, audit logs, background-job visibility, observability, support tooling, and environment-based secure configuration. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.11, 5, 7 | Admin dashboard displays provider status, last successful run, freshness/error counts, and audit trails restricted to admin role. | `B4`, `C2`, `C5`, `M1` |

### 15. Data provenance and licensing

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-054 | Data provenance and licensing | Maintain a source registry recording provider, licence, permitted use, fields, coverage, latency, rate limits, attribution, and retention rules; prefer licensed APIs/official datasets. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.2; `AGENTS.md`; `requirements-matrix.md` `PRD-011` | `C2` source registry enforces licence metadata per feed; unapproved/unlicensed feeds are rejected by policy/CI checks. | `OPEN_DECISIONS.md` #2, #3 |
| REQ-055 | Data provenance and licensing | Retain provider/source, publication/event timestamp, ingestion timestamp, adjustment basis, and quality/freshness state on every observation; separate raw observations from normalized and derived data and ensure idempotent ingestion. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.2, 4; `AGENTS.md` | Schema and ingestion tests (`C3`) verify repeated runs are idempotent and raw records remain immutable/traceable. | `C2`, `C3` |
| REQ-056 | Data provenance and licensing | Never silently mix EOD, delayed, live, or synthetic/demo data; clearly label synthetic/demo data in UI, APIs, and fixtures. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.2; `AGENTS.md` | Visual/API badges clearly indicate `EOD`, `Delayed`, `Live`, or `Synthetic/Demo`; mixed-tier series are rejected or segmented. | `OPEN_DECISIONS.md` #4 |
| REQ-057 | Data provenance and licensing | Select approved market/fundamental/fund/news/announcement data vendors and confirm licences, pricing, attribution, redistribution, caching, and retention rights. | Open Decision | `OPEN_DECISIONS.md` #2, #3; `MASTER_BLUEPRINT.md` Sec 9 #2; `requirements-matrix.md` `PRD-016` | Signed/verified licence checklist and vendor ADR approved before `C2`/`C3`/`G1`/`J1` integration. | Gates `C2`–`C5`, `D1`, `G1`, `J1` |
| REQ-058 | Data provenance and licensing | Define the exact freshness promise (EOD vs delayed vs live) per module and staleness thresholds for visible stale warnings. | Open Decision | `OPEN_DECISIONS.md` #4; `MASTER_BLUEPRINT.md` Sec 9 #3 | Freshness SLA matrix approved per module before `C5`, `E2`, `F1`, `G1`. | Gates `C5`, `E2`, `F1` |
| REQ-059 | Data provenance and licensing | Decide initial exchange coverage: NSE-only vs NSE + BSE. | Open Decision | `OPEN_DECISIONS.md` #1; `MASTER_BLUEPRINT.md` Sec 2.1, 9 #1; `requirements-matrix.md` `PRD-015` | Product-owner exchange scope recorded in `OPEN_DECISIONS.md` / ADR before `C1` reconciliation. | Gates `C1`, `C2`, `E1` |

### 16. Financial correctness

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-060 | Financial correctness | Use decimal-safe arithmetic (no binary floating-point rounding drift) for all monetary amounts, prices, quantities, and financial ratios. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.3, 5; `AGENTS.md`; `requirements-matrix.md` `PRD-012` | Unit tests verify exact decimal arithmetic and rounding behavior across currency, percentage, and ratio boundaries. | None |
| REQ-061 | Financial correctness | Model splits, bonuses, dividends, rights issues, mergers, symbol changes, and delistings; use stable internal instrument IDs so mutable symbols/names never break history. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.1, 2.3; `C1`, `C4` | Known-answer corporate-action tests (`C4`) and symbol-rename/delisting reconciliation tests (`C1`) pass. | `C1`, `C4` |
| REQ-062 | Financial correctness | Define corporate-action price-adjustment default methodology (split/bonus-only vs total-return dividend-adjusted) across charts, indicators, and backtests, and define delisted-symbol retention rules. | Open Decision (adjustment settled 2027-01-01 in `docs/tasks/corporate-actions.md`; total return and delisted symbols still open) | Gap / Newly Proposed (derived from `MASTER_BLUEPRINT.md` Sec 2.3, 3.4, 3.7) | Approved methodology documented in ADR/formula spec and tested in `C4`, `F2`, and `I2`. | Gates `C4`, `F2`, `F3`, `I2` |
| REQ-063 | Financial correctness | Define portfolio tax/cost-basis lot-matching convention (FIFO vs weighted-average cost) and standard INR currency/numbering precision rules. | Open Decision | Gap / Newly Proposed (derived from `MASTER_BLUEPRINT.md` Sec 3.6) | Approved lot-matching specification documented before `H1`/`H2` ledger and P&L implementation. | Gates `H1`, `H2` |

### 17. UX and accessibility

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-064 | UX and accessibility | Provide fast sortable/filterable tables, saved views, configurable columns, inline metric definitions, visible as-of timestamps, and source/freshness indicators. | Proposed | `MASTER_BLUEPRINT.md` Sec 2.4 | UI tests verify column persistence, sorting, metric-definition tooltips/popovers, and timestamp/freshness badges. | `E3`, `F1`, `G3` |
| REQ-065 | UX and accessibility | Every data-driven view must implement explicit loading, empty, partial, stale, and error UI states. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.4, 10 (DoD) | Component/E2E tests exercise all five states (`loading`, `empty`, `partial`, `stale`, `error`) per module. | Enforced by Section 10 DoD |
| REQ-066 | UX and accessibility | Deliver a desktop-first responsive dashboard with mobile usability for watchlists and portfolio snapshots, plus keyboard navigation, accessible labels, sufficient contrast, and non-colour status cues. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.4, 10 | Keyboard-only navigation audit, axe/a11y checks, and non-colour status-cue verification pass. | Target WCAG conformance level is a gap (REQ-067) |
| REQ-067 | UX and accessibility | Target WCAG 2.1 Level AA accessibility conformance, `Asia/Kolkata` (`IST`) timestamp display conventions, and explicit browser/viewport support matrix. | Proposed | Gap / Newly Proposed (operationalizing `MASTER_BLUEPRINT.md` Sec 2.4) | Product owner confirms WCAG 2.1 AA target and supported browser/mobile viewports; automated a11y checks pass in CI. | Requires owner validation |

### 18. Security and privacy

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-068 | Security and privacy | Enforce user data isolation, role-based authorization, secure session/token handling, and environment-based secrets management (never commit secrets, credentials, or private user data to source control). | Agreed | `MASTER_BLUEPRINT.md` Sec 2.5, 5; `AGENTS.md`; `requirements-matrix.md` `PRD-013` | Authorization tests confirm cross-tenant/cross-user access is denied; secret-scanning checks pass in CI. | `B3`, `B4`, `M3` |
| REQ-069 | Security and privacy | Protect all endpoints and data pipelines against SQL injection (allowlists + parameterized queries), CSRF, XSS, SSRF, and abusive request rates. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.5, 3.1; `AGENTS.md` | Security test suite (`M3` + module tests) verifies CSRF/XSS/SSRF/SQLi defenses and rate-limiting behavior. | `B4`, `E1`, `M3` |
| REQ-070 | Security and privacy | Maintain security audit trails and user data export/deletion workflows across private user-owned records (portfolios, watchlists, saved screens, notes, trade journals). | Agreed | `MASTER_BLUEPRINT.md` Sec 2.5, 3.6, 3.9 | Export generates complete user-owned bundle; deletion removes/anonymizes private records per retention policy and logs audit event. | Gap: retention & deletion SLAs (REQ-072) |
| REQ-071 | Security and privacy | Complete applicable Indian legal, privacy (DPDP), market-data, consumer, and financial-promotion compliance review before any public launch. | Open Decision | `OPEN_DECISIONS.md` #14; `MASTER_BLUEPRINT.md` Sec 9 #13 | Legal/compliance checklist signed off prior to public multi-user release (`M4`). | Gates public launch (`M3`, `M4`) |
| REQ-072 | Security and privacy | Define concrete data-retention windows, account-deletion SLA, and audit-log immutability/retention requirements for private user data and provider caches. | Proposed | Gap / Newly Proposed (derived from `MASTER_BLUEPRINT.md` Sec 2.2, 2.5, 3.11 & `OPEN_DECISIONS.md` #3, #14) | Retention schedule approved by owner and reconciled with vendor retention caps before production release (`M3`, `M4`). Security log: 1 year, approved `2026-12-28`; the rest is open. | `OPEN_DECISIONS.md` #3, #14 |

### 19. Operations and reliability

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-073 | Operations and reliability | Run ingestion and derived-calculation jobs idempotently with bounded retries, dead-letter/error visibility, and freshness/completeness/duplicate/outlier monitoring. | Agreed | `MASTER_BLUEPRINT.md` Sec 4, 5; `C3`, `C5` | `C3`/`C5`/`M1` tests verify job retries, dead-letter inspection, and automated data-quality alert reports. | `C3`, `C5`, `M1` |
| REQ-074 | Operations and reliability | Provide structured logging, application metrics, distributed/request tracing, health checks, and CI pipelines (formatting, lint, type checks, automated tests, dependency scanning). | Proposed | `MASTER_BLUEPRINT.md` Sec 5, 6; `B2`, `B3`, `M1` | `B3` CI passes on every PR; `M1` dashboards/logs surface job failures and ingestion health. | `B2`, `B3`, `M1` |
| REQ-075 | Operations and reliability | Verify documented deployment, backup, restore drill, and rollback runbooks with measured performance profiling on realistic workloads before release. | Proposed | `MASTER_BLUEPRINT.md` Sec 6, 7, 11 (`M2`, `M4`) | Recorded restore-drill evidence, rollback test, and load/latency benchmark report (`M2`, `M4`) reviewed prior to release. | `M2`, `M4` |
| REQ-076 | Operations and reliability | Decide technology stack (backend, frontend, relational/time-series storage, cache, background workers, search engine, object storage, deployment/hosting) and monthly operating budget via ADRs; avoid microservices without measured need. | Open Decision | `OPEN_DECISIONS.md` #5, #12; `MASTER_BLUEPRINT.md` Sec 5, 9 #4, #11; `requirements-matrix.md` `PRD-017` | Initial ADRs (`A2`) and hosting budget approved before `B1`–`B3` scaffolding. | Gates `A2`, `B1`–`B3`, `K3` |
| REQ-077 | Operations and reliability | Define measurable non-functional SLOs/SLAs (screener query p95 latency and hard timeout, API availability target, and backup RPO/RTO targets). | Proposed | Gap / Newly Proposed (derived from `MASTER_BLUEPRINT.md` Sec 3.1, 7, `M2`, `M4`) | Quantitative SLO/RPO/RTO targets approved by product owner and tested in `M2` and `M4`. | Requires owner validation |

### 20. MVP scope and release boundaries

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-078 | MVP scope and release boundaries | Recommended MVP first release covers Phases 0–4 core equity discovery: instrument master, approved EOD market data, limited verified fundamental metrics, value/quality & swing-momentum templates, custom filters, explainable results table, saved screens, company detail (chart, core financials, freshness), watchlists, authentication, admin data-health view, and CI. | Proposed | `MASTER_BLUEPRINT.md` Sec 6, 7; `ROADMAP.md`; `requirements-matrix.md` `PRD-014` | Product owner formally approves MVP scope boundary and initial verified-fundamental metric subset. | `OPEN_DECISIONS.md` #1–#6 |
| REQ-079 | MVP scope and release boundaries | Defer live/intraday screening from initial MVP until licensed feed feasibility and cost are approved. | Proposed | `MASTER_BLUEPRINT.md` Sec 7; `ROADMAP.md` | MVP backlog (`Phase 0`–`Phase 4`) excludes live/intraday feeds unless owner overrides with approved feed ADR. | `OPEN_DECISIONS.md` #3, #8 |
| REQ-080 | MVP scope and release boundaries | Preserve Mutual Funds (`G1`–`G3`), Portfolio (`H1`–`H3`), Trading Lab (`I1`–`I4`), AI Research (`J1`–`J4`), Academy (`K1`–`K4`), and Trade Journal (`L1`–`L2`) as committed post-MVP product scope (deferred from release 1, never deleted). | Agreed | `MASTER_BLUEPRINT.md` Sec 1.1, 7; `ROADMAP.md` | All post-MVP modules remain tracked in `TASK_TRACKER.csv` and Jira (`SIP-38`–`SIP-57`) with intact dependencies. | Phased delivery (`Phase 5`–`Phase 9`) |
| REQ-081 | MVP scope and release boundaries | Enforce MVP release gate: confirmed data licence, reconciled instrument master, historical EOD loaded, freshness/gaps visible, formulas reviewed & tested, unsafe filters rejected, reproducible results, stale/missing data never treated as zero/current, user data isolated, and CI + backup/restore verified. | Proposed | `MASTER_BLUEPRINT.md` Sec 7, 10 | Signed release checklist linking test reports, formula validations, licence proof, CI runs, and restore drill before launch. | Phases 0–3, `M4` |

### Additional Traceable Requirements (Detailed Baseline Coverage)

| Req ID | Module / Category | Requirement Description | Classification | Source / Reference | Acceptance Criteria / Evidence Needed | Dependencies / Unresolved Questions |
|---|---|---|---|---|---|---|
| REQ-082 | Data provenance and licensing | Separate logical data layers cleanly: master/reference data, raw provider observations, normalized data, derived metrics, and user-owned records. | Proposed | `MASTER_BLUEPRINT.md` Sec 4 | Architecture review (`B1`) and database schema verify raw provider payloads are stored separately from derived/user tables. | `A2`, `B1` |
| REQ-083 | Operations and reliability | Start with a modular monolith with explicit domain boundaries and separate provider adapters from domain logic; typed APIs and schema-validated contracts. | Proposed | `MASTER_BLUEPRINT.md` Sec 5 | Domain-boundary ADR (`A2`) and `B1` skeleton enforce adapter/domain separation without premature microservices. | `A2`, `B1` |
| REQ-084 | Operations and reliability | Time-series storage strategy (PostgreSQL partitioning/Timescale vs alternative) must be selected and documented via ADR after evaluating data depth/volume. | Open Decision | `MASTER_BLUEPRINT.md` Sec 4, 5 | Time-series ADR recorded in `A2` prior to `C3` schema migration. | `OPEN_DECISIONS.md` #5, #7 |
| REQ-085 | Stock Screener | Screener execution engine must be bounded (max result page size, query cost/timeout limits) and reproducible against versioned screen/formula snapshots. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.1; `E2` | Stress/boundary tests prove oversized or deeply nested filter queries terminate cleanly within timeout bounds. | `E1`, `E2` |
| REQ-086 | Fundamental research | Distinguish standalone vs consolidated statements explicitly everywhere ratios or statement tables are displayed or compared across peers. | Agreed | `MASTER_BLUEPRINT.md` Sec 2.3, 3.2 | Tests and UI labels reject or flag inadvertent mixing of standalone and consolidated peer figures. | `D1`, `D2`, `OPEN_DECISIONS.md` #6 |
| REQ-087 | Fundamental research | Expose calculation outliers and missing-input gaps alongside peer and multi-period comparisons rather than hiding or interpolating them silently. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.3 | UI/API responses return explicit gap/reason codes when numerator/denominator inputs are absent or stale. | `D3` |
| REQ-088 | Technical analysis | Maintain a clear domain boundary between raw indicator outputs and trading/screening signals or rules built on top of them. | Agreed | `MASTER_BLUEPRINT.md` Sec 3.4; `F4` | Indicator API/module returns numeric series only; signal/rule evaluation resides in dedicated rule layer (`F4`). | `F2`, `F4` |
| REQ-089 | Mutual Fund Screener | Define benchmark mapping rules (including Total Return Index `TRI` vs Price Return Index `PRI` parity) and NAV holiday/cutoff conventions for mutual-fund return analytics. | Open Decision | Gap / Newly Proposed (derived from `MASTER_BLUEPRINT.md` Sec 3.5) | Benchmark and NAV date-convention rules approved before `G2`/`G3` return comparisons. | Gates `G2`, `G3` |
| REQ-090 | Mutual Fund Screener | Restrict mutual-fund portfolio holdings, sector exposure, and overlap displays unless licensed and verified complete; otherwise surface explicit coverage caveats. | Agreed | `MASTER_BLUEPRINT.md` Sec 3.5 | Holdings/overlap UI is gated on `C2` source licence & completeness flags; incomplete data displays explicit caveat. | `G1`, `G3`, `OPEN_DECISIONS.md` #2, #3 |
| REQ-091 | Portfolio | Document exact treatment of dividends, brokerage charges, STT/taxes, and corporate actions inside portfolio cost basis and XIRR calculations. | Agreed | `MASTER_BLUEPRINT.md` Sec 3.6; `AGENTS.md` | Formula documentation and fixture tests (`H2`) cover cash dividends, splits, bonuses, rights, and transaction charges. | `H1`, `H2`, `REQ-063` |
| REQ-092 | Trading Lab and backtesting | Store immutable run metadata on every backtest: strategy version, parameter values, dataset snapshot/as-of range, run timestamp, and backtest engine version. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.7 | Re-running a stored backtest snapshot against identical data reproduces identical trades and metrics. | `I1`, `I2` |
| REQ-093 | AI Research | Maintain a versioned prompt registry and record prompt version, model/provider version, and retrieved context references for every AI research artifact. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.8; `J2` | Every persisted or displayed AI report links to immutable prompt version, model identifier, and evidence IDs. | `J1`, `J2`, `J3` |
| REQ-094 | AI Research | Define quantitative acceptance gates for AI evaluation (`J4`): minimum citation-coverage threshold, zero ungrounded numeric claims, prompt-injection pass criteria, and per-user rate/cost caps. | Open Decision | Gap / Newly Proposed (derived from `MASTER_BLUEPRINT.md` Sec 3.8, 11 `J4`) | Evaluation thresholds and token/cost budgets approved by owner prior to `J4` sign-off. | Gates `J2`, `J4`, `OPEN_DECISIONS.md` #10 |
| REQ-095 | Academy / LMS | Support content versioning so learner progress and quiz attempt history remain coherent when authors revise and republish lessons. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.10; `K1`, `K2` | Tests verify editing/drafting a new lesson version does not corrupt completed learner progress or historical quiz scores. | `K1`, `K2` |
| REQ-096 | Academy / LMS | Define concrete Elasticsearch outage fallback behavior (e.g., PostgreSQL keyword/tag filtering or degraded-search notice) and attachment/media upload size & format limits. | Proposed | Gap / Newly Proposed (derived from `MASTER_BLUEPRINT.md` Sec 3.10) | Fallback behavior tested under simulated search-service outage (`K3`); upload validator tests enforce max size/MIME allowlist. | `K1`, `K3` |
| REQ-097 | Trade Journal | Support optional linkage between Trade Journal entries (`L1`), Trading Lab strategies (`I1`), and Portfolio transactions (`H1`) without leaking private journal notes into shared/AI contexts. | Proposed | `MASTER_BLUEPRINT.md` Sec 3.9; `AGENTS.md` | Integration tests verify valid cross-links and confirm journal notes are excluded from AI prompts unless explicit consent is granted. | `H1`, `I1`, `J2`, `L1` |
| REQ-098 | Trade Journal | Define maximum attachment count, file size, and allowed MIME types (and malware/EXIF hygiene) for Trade Journal screenshots and notes. | Proposed | Gap / Newly Proposed (derived from `MASTER_BLUEPRINT.md` Sec 3.9) | Upload validation tests reject disallowed MIME types, oversized payloads, and unauthenticated attachment access. | `L1`, `M3` |
| REQ-099 | Stock Screener | Define supported notification channels (in-app, email, push/webhook), opt-in consent, and quiet-hour/throttling defaults for later-stage screen alerts (`E5`). | Open Decision | Gap / Newly Proposed (derived from `MASTER_BLUEPRINT.md` Sec 3.1, 11 `E5`) | Alert channel scope and consent policy approved before `E5` implementation. | Gates `E5` |
| REQ-100 | Product vision and objectives | Reconcile `docs/requirements/requirements-matrix.md` (`PRD-001`–`PRD-017`) and `docs/planning/REQUIREMENTS_MATRIX.md` (`REQ-001`–`REQ-106`) so a single canonical requirements artifact is designated by the product owner. | Open Decision | Audit finding (`docs/requirements/requirements-matrix.md` vs `SIP-14` deliverable) | Product owner approves designating `docs/planning/REQUIREMENTS_MATRIX.md` as canonical (and archiving/linking the older summary). | `SIP-14` owner review |
| REQ-101 | Data provenance and licensing | Track a stable cross-reference between the 14 open decisions (`OPEN_DECISIONS.md`) and the 9 free-text decision gates in `TASK_TRACKER.csv` (`C2`, `D2`, `F2`, `G1`, `H1`, `J1`, `J2`, `K1`, `K3`). | Proposed | Audit finding (`TASK_TRACKER.csv` vs `OPEN_DECISIONS.md`) | Every open decision has a numbered ID mapped explicitly to gated tasks in `A2` / `OPEN_DECISIONS.md`. | `A1`, `A2` |
| REQ-102 | UX and accessibility | Standardize Indian market number formatting (INR `₹`, lakhs/crores vs full numeric precision in exports) and `IST (Asia/Kolkata)` session/date display conventions across UI and exports. | Open Decision | Gap / Newly Proposed (derived from `MASTER_BLUEPRINT.md` Sec 2.1, 2.3, 2.4) | Display/export formatting convention approved before `E3` and `F1` UI implementation. | Gates `E3`, `F1`, `H3` |
| REQ-103 | MVP scope and release boundaries | Define the exact list of "limited verified fundamental metrics" included in the initial MVP Stock Screener (`Phase 3`) and Company Detail (`Phase 4`). | Open Decision | `MASTER_BLUEPRINT.md` Sec 7; `OPEN_DECISIONS.md` #6 | Product owner approves initial MVP metric subset alongside `D2` metric definitions. | Gates `D2`, `D3`, `E1`–`E3`, `F1` |
| REQ-104 | Data provenance and licensing | Enforce provider licence retention limits and attribution strings automatically in exports, company pages, and cached datasets. | Proposed | `MASTER_BLUEPRINT.md` Sec 2.2; `AGENTS.md` | Automated tests verify required attribution renders on views/exports and retention purge jobs honour configured vendor TTLs. | `C2`, `OPEN_DECISIONS.md` #3 |
| REQ-105 | Security and privacy | Verify that all AI-assisted development and runtime AI calls obey entitlement, rate-limit, and data-handling terms (never assuming bundled consumer plans grant commercial API rights). | Agreed | `MASTER_BLUEPRINT.md` Sec 8; `AGENTS.md` | Provider config (`J2`) and legal/operations review verify valid API terms before enabling AI Research features. | `OPEN_DECISIONS.md` #10, #14 |
| REQ-106 | Operations and reliability | Require reproducible local development setup, example environment configs (zero secrets), and passing health checks prior to feature development. | Proposed | `MASTER_BLUEPRINT.md` Sec 5, 6, 11 (`B2`) | Clean-checkout setup runbook succeeds locally and in CI with health check returning `200 OK`. | `A2`, `B1`, `B2` |

---

## 3. Open Questions, Conflicts, and Gaps

### 3.1 Conflicting Requirements Found

1. **Open-decision count & numbering conflict across three files:**
   - [MASTER_BLUEPRINT.md](../../MASTER_BLUEPRINT.md) Section 9 lists **13** open decisions.
   - [CHECKPOINT.md](CHECKPOINT.md) lists **10** open decisions (merging several items).
   - [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md) lists **14** open decisions (adding tenancy/product model `#11` and splitting vendor selection `#2` from licensing/use rights `#3`).
   - *Resolution needed:* Confirm [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md) (14 items) as the canonical decision list and sync `CHECKPOINT.md` / `MASTER_BLUEPRINT.md` references after `A1` review.
2. **Duplicate requirements-matrix documents:**
   - [requirements-matrix.md](../requirements/requirements-matrix.md) (`PRD-001`–`PRD-017`) already existed in `docs/requirements/`, while `SIP-14` (`A1`) specifies `docs/planning/REQUIREMENTS_MATRIX.md`.
   - *Resolution needed:* Product owner should confirm whether `docs/planning/REQUIREMENTS_MATRIX.md` supersedes `docs/requirements/requirements-matrix.md` (`REQ-100`).
3. **Stock Screener intraday / VWAP vs MVP deferral tension:**
   - `MASTER_BLUEPRINT.md` Section 1.1 & 3.1 list intraday/day-trading screening and VWAP, and `PRD-003` in `requirements-matrix.md` marks equity screening (including intraday) `Agreed`.
   - `MASTER_BLUEPRINT.md` Section 7 (`Proposed` MVP recommendation) defers live/intraday screening until licensed feed feasibility and cost are approved.
   - *Resolution needed:* Confirm that intraday/VWAP screening remains **Agreed** full-product scope while **deferred** from the initial EOD MVP (`REQ-078`, `REQ-079`).
4. **Authentication in Phase 1 (`B4`) vs unresolved tenancy/user model (`OPEN_DECISIONS.md` #11):**
   - `MASTER_BLUEPRINT.md` Section 7 includes authentication in the MVP and `TASK_TRACKER.csv` places `B4` in Phase 1, yet `OPEN_DECISIONS.md` #11 leaves `"personal tool first or multi-user SaaS; tenancy and authorization requirements"` open.
   - *Resolution needed:* Owner decision on single-owner vs multi-user tenancy is required before `B4` implementation (`REQ-008`).
5. **Minor workflow-wording lag in `MASTER_BLUEPRINT.md`:**
   - `MASTER_BLUEPRINT.md` lines 167 and 200 still mention `Review` status and `the task issue` rather than Jira `SIP-XX` (`To Do` / `In Progress` / `Done`), though [AGENTS.md](../../AGENTS.md), [CONTRIBUTING.md](../../CONTRIBUTING.md), [JIRA_WORKFLOW.md](JIRA_WORKFLOW.md), and [CHECKPOINT.md](CHECKPOINT.md) were aligned in `SIP-16` (`PR #51`).

### 3.2 Missing Requirements (Gaps)

1. **Quantitative non-functional SLOs/SLAs (`REQ-077`):** No numerical latency limits (screener p95/timeout, chart render time), availability targets, concurrency targets, or backup RPO/RTO targets.
2. **Data retention, deletion & DPDP privacy specifics (`REQ-072`):** No concrete retention periods, account-deletion SLAs, or Indian Digital Personal Data Protection (DPDP) consent/notice requirements.
3. **Corporate-action adjustment default & delisted-symbol retention (`REQ-062`):** No specified default between split/bonus-only adjustment vs dividend-adjusted total return for charts, indicators, and backtests, nor explicit delisted-history depth rules.
4. **Portfolio lot-matching & INR precision rules (`REQ-063`, `REQ-102`):** No specified cost-basis lot-matching method (`FIFO` vs weighted average) or INR/lakhs-crores display vs export precision rules.
5. **Mutual-fund benchmark (`TRI` vs `PRI`) & NAV holiday conventions (`REQ-089`):** Missing rules for total-return vs price-return benchmark comparison and non-business-day NAV alignment.
6. **AI evaluation pass gates & cost controls (`REQ-094`):** Missing numeric thresholds for `J4` citation coverage, hallucination tolerance, prompt-injection pass criteria, and user token/cost limits.
7. **Screen alert channels (`REQ-099`), LMS fallback & upload limits (`REQ-096`, `REQ-098`):** Missing supported notification channels for `E5`, exact fallback UX when Elasticsearch is down (`K3`), and file-size/MIME limits for LMS downloads (`K1`) and journal screenshots (`L1`).
8. **Accessibility conformance level & browser support (`REQ-067`):** Missing explicit WCAG target (e.g., WCAG 2.1 AA) and supported browser/mobile viewport matrix.

### 3.3 Ambiguous Requirements

1. **"Limited verified fundamental metrics" (`MASTER_BLUEPRINT.md` Sec 7):** Unclear which subset of the 17+ candidate metrics in Section 3.1 ships in MVP (`REQ-103`).
2. **"Fast sortable/filterable tables" & "mobile usability for watchlists and portfolio snapshots" (`Sec 2.4`):** Lacks row-scale target, virtualization threshold, and mobile screen boundaries.
3. **"Configurable scores must expose methodology and weights" (`Sec 3.3`):** Unclear whether users author custom weighted scores in Phase 3/4 or only inspect platform-provided transparent scores.
4. **"Point-in-time historical data" (`Sec 3.7`):** Unclear whether vendors can supply true filing/announcement dates for fundamentals (`as-reported` point-in-time) vs restated period-end dates (`OPEN_DECISIONS.md` #2, #6).
5. **"User controls AI provider" (`Sec 3.8`):** Unclear whether this means selecting among platform-hosted models, bringing user-owned API keys (BYOK), or both (`OPEN_DECISIONS.md` #10).
6. **Free-text decision gates in `TASK_TRACKER.csv` (`REQ-101`):** Nine tasks reference informal gate labels (`provider decision`, `metric definitions`, `indicator definitions`, `portfolio scope`, `source licence decisions`, `AI provider/privacy decisions`, `content licensing`, `search ADR`) without 1:1 IDs linking back to `OPEN_DECISIONS.md`.

### 3.4 Decisions Requiring Product-Owner Input

All 14 items in [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md) remain open, plus newly surfaced A1 decisions:
1. **Exchange coverage:** NSE-only vs NSE + BSE (`REQ-059`).
2. **Data vendors & licensing:** Approved providers, permitted use, attribution, caching, and redistribution rights (`REQ-057`).
3. **Freshness promises & intraday feasibility:** EOD vs delayed vs live per module; intraday cost/feasibility (`REQ-058`, `REQ-030`).
4. **Technology & time-series stack:** Backend, frontend, database, time-series storage, cache, jobs, search, object storage, and deployment ADRs (`REQ-076`, `REQ-084`).
5. **Charting library & licence:** Commercial vs OSS charting choice (`REQ-030`).
6. **Metric & indicator definitions + MVP subset:** Exact formulas, TTM, consolidated/standalone, restatements, corporate-action adjustment defaults, and initial MVP metric list (`REQ-026`, `REQ-062`, `REQ-103`).
7. **Historical depth & granularity:** Years of EOD/intraday history (`REQ-041`).
8. **Portfolio cost basis & import scope:** FIFO vs weighted average, CSV formats, and future broker scope (`REQ-037`, `REQ-063`).
9. **Mutual-fund benchmarks (`TRI` vs `PRI`) & NAV conventions (`REQ-089`).**
10. **AI provider policy, BYOK vs API, private-data consent, evaluation thresholds, and budget (`REQ-046`, `REQ-094`).**
11. **Tenancy & hosting budget:** Personal tool vs multi-user SaaS, monthly operating budget (`REQ-008`, `REQ-076`).
12. **Academy content licensing & video hosting (`REQ-049`).**
13. **Legal/compliance review, data-retention SLAs, alert channels, WCAG target, and INR formatting (`REQ-071`, `REQ-072`, `REQ-099`, `REQ-067`, `REQ-102`).**
14. **Canonical requirements matrix file designation (`REQ-100`).**

### 3.5 Requirements Without Measurable Acceptance Criteria Yet

The following requirements cannot yet be assigned quantitative pass/fail thresholds until the associated Open Decisions or Gaps are decided by the product owner:
- **Market coverage & instrument completeness (`REQ-059`):** Cannot verify target exchange/universe count until `NSE` vs `NSE+BSE` is chosen.
- **Freshness SLA & staleness thresholds (`REQ-058`):** Cannot define exact max age in seconds/minutes/hours until EOD/delayed/live promises and vendors are chosen.
- **Fundamental formula & MVP metric fixtures (`REQ-026`, `REQ-103`):** Cannot lock exact numerical test fixtures for ROE/ROCE/EV/EBITDA/TTM or corporate-action adjustments (`REQ-062`) until definitions are approved.
- **Historical depth & intraday backtesting (`REQ-041`, `REQ-030`):** Cannot set bar-count coverage or intraday VWAP acceptance tests until depth/intraday feasibility are decided.
- **Portfolio cost basis & CSV imports (`REQ-037`, `REQ-063`):** Cannot write definitive realized-P&L tax/lot fixtures or broker-CSV parsers until FIFO vs weighted-average and CSV formats are selected.
- **AI evaluation pass gates (`REQ-094`, `REQ-046`):** Cannot set numeric hallucination/citation/latency/cost pass thresholds until AI provider and budget policy are approved.
- **Performance, scalability, availability, and RPO/RTO (`REQ-077`, `REQ-075`, `REQ-076`):** Cannot benchmark concrete concurrency, screener p95 latency, or restore RTO/RPO targets until stack, tenancy (`REQ-008`), and hosting budget are decided.
- **Legal/compliance sign-off (`REQ-071`, `REQ-072`):** Cannot finalize DPDP retention/deletion SLA tests or regulatory disclaimer checks until legal/compliance scope is reviewed.

### 3.6 Product-Owner Alignment Recorded (2026-12-03 Review Session)

The baseline `REQ-001`–`REQ-106` table and classifications above are preserved intact pending formal PR #52 acceptance and `A2` (`SIP-15`) ADR formalization. During the interactive `2026-12-03` product-owner review session, the product owner confirmed the following `A1` scope and policy directions (with technical stack, VPS memory-budget, and provider-licensing ADRs scoped to `A2` / `SIP-15`):

1. **Canonical requirements & decision artifacts (`REQ-100`):** Designate `docs/planning/REQUIREMENTS_MATRIX.md` as the canonical requirements baseline and [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md) (`14` items) as the canonical open-decisions register, while preserving [requirements-matrix.md](../requirements/requirements-matrix.md) (`PRD-001`–`PRD-017`) untouched for historical traceability.
2. **Product model & exchange universe (`REQ-008`, `REQ-059`):** Start as a personal-first deployment with user-scoped schema and auth ready for future SaaS; cover `NSE` (equities, ETFs, indices) first with ISIN/multi-exchange modeling ready for `BSE` later.
3. **MVP freshness, historical depth & screener scope (`REQ-030`, `REQ-041`, `REQ-058`, `REQ-078`, `REQ-079`, `REQ-103`):** Include **both EOD and `15-min` delayed intraday** freshness in the initial MVP (updating earlier EOD-only deferral in Section 20 / `REQ-079`, backed by `10+ years` EOD and `1–2 years` `15-min` intraday bars), and deliver the **full multi-year ratio suite (`25+` metrics including `3Y`/`5Y`/`10Y` CAGR, working capital, and transparent `Piotroski`/`F-score`-style composites)** in Screener MVP (`Phase 3`).
4. **Financial methodology, Portfolio & Mutual Funds (`REQ-026`, `REQ-062`, `REQ-063`, `REQ-089`, `REQ-102`):** Standardize on consolidated-first financials with explicit standalone fallback & toggle (never mixed silently), `TTM` = trailing 4 quarters, split+bonus adjusted prices by default (raw retained + optional dividend-adjusted total return); `FIFO` lot matching for Portfolio realized P&L/tax basis (with Avg Cost reference) and manual + broker/RTA CSV import templates in Phase 6 (live broker OAuth deferred); mandatory `TRI` benchmark parity for Mutual Funds (`PRI` fallback flagged explicitly) with prior-available-NAV alignment on holidays; INR (`₹`) Indian comma grouping / Lakhs-Crores display (`Decimal` exact hover & raw numeric exports); and `IST (Asia/Kolkata)` timestamps throughout.
5. **Alert channels, measurable SLOs, accessibility & compliance (`REQ-067`, `REQ-071`, `REQ-077`, `REQ-099`):** Support in-app + Email (`SMTP`) + optional Telegram/Webhook screen alerts (`E5`) with throttling and quiet hours; set baseline targets at Screener `p95 <= 500 ms` (`5 s` hard query timeout), API `p95 <= 300 ms`, daily backups (`RPO <= 24 h`, `RTO <= 2 h`), and `WCAG 2.1 AA` desktop-first + mobile `>= 375 px` snapshots; implement disclaimers, attribution, consent toggles, and user export/deletion across Phases 1–10 while gating any multi-user/public launch on formal Indian SEBI/DPDP legal sign-off in Phase 10.
6. **Follow-up in `A2` (`SIP-15`):** Formalize the owner-selected stack (`FastAPI`, `React + Vite + TypeScript`, `PostgreSQL 16 + TimescaleDB + Celery/Redis + Elasticsearch`, `TradingView Lightweight Charts + Recharts/ECharts`), `$20–$40/mo` VPS memory limits, provider-adapter licensing strategy, BYOK AI policy, LMS hosting, and test strategy in [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md) and Phase 0 ADRs after `A1` is approved.
