# Stock Intelligence Platform
## Master Product, Architecture and AI-Assisted Delivery Blueprint

**Repository:** https://github.com/linuxfullstackdev/stock-intelligence-platform  
**Version:** 1.0  
**Prepared:** 1 December 2026  
**Status:** Product baseline. Agreed requirements are preserved; proposals and open decisions are not approved until the product owner records them.

## 0. How to use this blueprint

This repository is the single source of truth. Read this document, AGENTS.md, the checkpoint, task register and relevant ADRs before coding.

Requirement labels:
- **Agreed:** previously established product direction or capability.
- **Proposed:** recommended approach requiring validation.
- **Open decision:** must be decided by the product owner.

Build a research and decision-support platform, not a black-box trading adviser. Every metric, screen result, signal and AI conclusion must be traceable to source data, formula, timestamp and methodology. Users make final investment decisions.

## 1. Product vision and scope

Create a comprehensive Stock Intelligence Platform for Indian equities and mutual funds. The product brings discovery, screening, research, trading practice, portfolio monitoring, learning and journaling into one modular application.

### 1.1 Main navigation — agreed
1. **Academy (LMS):** structured learning paths, courses/lessons, progress tracking, quizzes, bookmarks, notes and Elasticsearch full-text search.
2. **Stock Screener:** investment/value, swing-trading, intraday/day-trading, fundamental and technical screening; custom filters and saved screens.
3. **Trading Lab:** strategy definitions, historical backtesting, performance analysis and later paper-trading capabilities.
4. **Portfolio:** accounts, holdings, transactions, allocation, P&L, returns, risk and watchlists.
5. **AI Research:** evidence-backed company/stock research, peer comparison, filing/earnings summaries and question answering.
6. **Trade Journal:** trade thesis, setup, entry/exit, risk, screenshots/notes, outcomes, behavioural review and lessons.

Supporting capabilities include company/stock detail, fundamental research, technical analysis, mutual-fund screening, user accounts, administration and platform operations.

### 1.2 Users
Individual investors, swing/intraday traders, mutual-fund investors, learners, content authors and platform administrators.

### 1.3 Boundaries
In scope: Indian equities and mutual funds, market-data normalization, screeners, fundamentals, technical indicators, mutual-fund analysis, portfolio analytics, strategy research/backtesting, AI research, LMS, journaling, user accounts and administration.

Out of initial scope unless separately approved: brokerage order execution, custody, storing broker credentials, autonomous trading, guaranteed-return claims, personalized regulated investment advice, unlicensed data redistribution and scraping that violates provider terms.

## 2. Product-wide requirements

### 2.1 Instruments and markets
Indian stocks and mutual funds are core. NSE-only vs NSE+BSE is an open decision. Use stable internal instrument IDs; ticker symbols and company names are mutable attributes, not primary keys. Preserve ISIN, exchange, symbol, series, security type, listing/delisting state, corporate actions and name history. Keep equity, ETF, index, mutual fund, REIT/InvIT and other instrument types distinct.

### 2.2 Data provenance and licensing
Maintain a source registry containing provider, licence, permitted use, fields, coverage, latency, rate limits, attribution and retention rules. Prefer licensed APIs and official datasets. Do not assume free endpoints allow production use or redistribution. Every observation must retain source, source timestamp, ingestion timestamp, adjustment basis and quality/freshness state. Never silently mix live, delayed, EOD or sample data. Clearly label demo data.

### 2.3 Financial correctness
Use decimal-safe arithmetic for money and ratios. Define units, periods, rounding and null/zero handling. Distinguish standalone/consolidated, quarterly/annual, reported/derived and adjusted/unadjusted values. Document every formula's numerator, denominator, period and source. Handle splits, bonuses, dividends, rights, mergers, symbol changes and delistings. Historical screening/backtests must prevent look-ahead and survivorship bias and model costs/slippage/liquidity where data supports them.

### 2.4 UX
Fast sortable/filterable tables, saved views, configurable columns, clear metric definitions, visible as-of timestamps and source/freshness indicators. Provide loading, empty, partial, stale and error states. Desktop-first responsive dashboard with mobile usability for watchlists and portfolio snapshots. Accessible keyboard navigation, labels, contrast and non-colour status cues.

### 2.5 Security and privacy
User isolation, role-based authorization, secure sessions/tokens, secrets management, input validation, parameterized queries, rate limits, CSRF/XSS/SSRF protections, audit trails and export/delete workflows. Do not send private portfolio or journal data to AI providers without explicit consent and a documented policy.

## 3. Detailed module requirements

### 3.1 Stock Screener — core module
Screener families: value/long-term investment, quality/growth, dividend, momentum/trend swing, breakout/consolidation, pullback/mean reversion, intraday liquidity/volatility/range, combined fundamental+technical and watchlist-based screens. Templates are editable starting points, not recommendations.

Universe filters: exchange, index membership, sector/industry, instrument type, watchlist and market-cap band.

Fundamental filter candidates: market cap, revenue, revenue growth, operating profit/margin, net profit, EPS/EPS growth, ROE, ROCE, debt/equity, interest coverage, cash flow, book value, P/E, P/B, EV/EBITDA and dividend yield.

Technical filter candidates: price/returns, volume/average volume/relative volume, SMA/EMA, RSI, MACD, ATR, Bollinger Bands, ADX, 52-week high/low distance, volatility, trend state and VWAP where intraday data is licensed.

Filter operators: equals/not-equals, greater/less, between, percentage change, rank/percentile, cross-over/cross-under where meaningful. Support explicit AND/OR groups and nested conditions. Missing values must not silently become zero.

Results table: symbol, company, exchange, price/change, market cap, sector, requested metrics, condition match and data timestamp; configurable columns, sorting, pagination/virtualization, search, licensed export and drill-down. Explain why each result matched and why values may be missing.

Engine: typed filter DSL, allowlisted fields/operators, safe compiler to parameterized queries, query limits/timeouts, indexes, caching, versioned screen definitions and formula versions. Never accept arbitrary SQL.

Saved screens: private screens, templates, clone/rename/tag/organize. Later alerts for entering/exiting a screen with frequency, throttling, trigger logic, observed time and freshness.

### 3.2 Company / Stock Detail
Company identity (name, symbols, ISIN, exchange, sector, industry, listing status); price charts with timeframe and adjustment basis; income statement, balance sheet and cash flow; quarterly/annual history and consolidated/standalone toggle; ratios and valuation history; peers; shareholding/corporate actions where licensed; permitted filings/news/announcements with timestamps; technical chart/indicators; notes, watchlists and links to AI research/journal.

### 3.3 Fundamental Research
Normalize statements and calculate ratios in a dedicated domain layer. Provide formula dictionary and source lineage. Compare periods and peers; expose outliers and gaps. Cover quality, growth, leverage, liquidity, profitability, cash conversion and valuation. Configurable scores must expose methodology and weights; do not present opaque buy/sell ratings.

### 3.4 Technical Analysis
Document indicator formulas, periods, warm-up rules and missing-data behavior. Initial candidates: SMA, EMA, RSI, MACD, Bollinger Bands, ATR, ADX, volume averages, relative volume, VWAP (intraday only), returns and rolling highs/lows. Support chart overlays, timeframe selection and annotations. Verify against independent fixtures. Do not calculate across unadjusted split boundaries without corporate-action handling. Distinguish indicator values from strategy signals.

### 3.5 Mutual Fund Screener and Analysis
Search/filter by AMC, category/subcategory, direct/regular plan, growth/IDCW option, benchmark, risk, expense ratio, AUM, returns and inception date where available. Preserve distinct scheme/plan/option identities. Compare returns with consistent date conventions; provide rolling returns, drawdown, volatility and risk-adjusted measures with period/methodology. Show portfolio holdings/sector exposure/overlap only when licensed and complete. Calculators disclose assumptions and never imply future returns. Show source, NAV date and caveats.

### 3.6 Portfolio
Support portfolios, accounts, holdings, cash and transactions. Transaction types include buy, sell, dividend, split, bonus, rights, fees/taxes and audited corrections/transfers. Manual entry/CSV import first; broker integration requires separate security/provider review. Calculate average cost, realized/unrealized P&L, market value, allocation, sector concentration, benchmark comparison and XIRR/cash-flow-aware returns. Document dividend, charges and corporate-action treatment. Provide privacy/export/delete controls.

### 3.7 Trading Lab
Versioned strategy definitions: universe, timeframe, entry/exit, stop, sizing, filters and capital. Use point-in-time historical data and anti-look-ahead controls. Include brokerage, taxes/fees, slippage, spread, liquidity and missing/rejected bars where data supports them. Metrics: total/annualized return, CAGR, drawdown, win rate, payoff, profit factor, expectancy, exposure, turnover, trade count and benchmark comparison. Use train/validation/test or walk-forward analysis; warn about overfitting. Store strategy version, parameters, dataset snapshot, run time and engine version. Paper trading may follow; no initial broker execution.

### 3.8 AI Research
User-triggered company analysis, peer comparison, earnings/filing summary, risk checklist and Q&A over permitted sources. Cite source title, URL/document, date, excerpt/page and retrieval timestamp when available. Separate sourced facts, calculations, interpretation and unknowns. Never invent data, statements, ratings or citations. Deterministic functions perform calculations; LLMs explain them. Record provider/model/version, prompt version, context references and generation time. User controls AI provider and whether private data can be included. Defend against prompt injection in retrieved content.

### 3.9 Trade Journal
Record thesis, instrument, direction, setup, entry, stop, target, size, exit, costs, result, attachments and notes. Include pre-trade checklist, confidence, planned/actual risk and post-trade review (rules followed, mistakes, behavioural tags, lessons). Link to Trading Lab strategies and Portfolio transactions where possible. Analyze by setup, time, instrument, holding period, win/loss, risk/reward and rule adherence. Private by default with retention/export/delete controls.

### 3.10 Academy (LMS)
Agreed capabilities: structured learning paths, progress tracking, quizzes, bookmarks and Elasticsearch full-text search. Hierarchy: Academy > learning path > course > module > lesson, with quizzes/resources. Support text, images, video embeds, downloads and interactive quizzes. Track enrollment, completion, quiz attempts/scores, time and last position. Bookmarks and personal notes. Elasticsearch search across permitted course content with filters/relevance tuning. Author workflow: draft, review, publish, archive and version. Roles for learner, author/editor and administrator. Provide re-indexing and graceful fallback if search is unavailable.

### 3.11 User/Admin/Operations
Registration/profile/preferences, role/permission management, admin data-source and ingestion health, audit logs, background jobs, observability, support tooling and secure configuration.

## 4. Logical data architecture

Core entities (proposed logical model): User, Role, Permission, Portfolio, Account, Transaction, HoldingSnapshot, Instrument, Exchange, InstrumentIdentifier, CorporateAction, PriceBar, MarketQuote, DataProvider, DataSource, IngestionRun, FinancialStatement, FinancialMetric, FormulaDefinition, ScreenDefinition, ScreenVersion, ScreenRun, ScreenResult, Watchlist, WatchlistItem, MutualFundScheme, SchemePlan, NAVObservation, Strategy, StrategyVersion, BacktestRun, BacktestTrade, ResearchReport, EvidenceReference, AIModelConfig, PromptTemplate, JournalEntry, JournalAttachment, LearningPath, Course, Module, Lesson, Enrollment, LessonProgress, Quiz, QuizAttempt, Bookmark and UserNote.

Separate master/reference data, raw provider observations, normalized data, derived metrics and user-owned records. Use stable IDs and temporal/version metadata. Time-series storage strategy is an ADR. Preserve raw provenance and make ingestion idempotent. Formula registry includes name, version, expression/implementation, inputs, units, period, adjustment basis, null behavior, source and tests.

## 5. Technical architecture — proposed baseline

No stack is approved yet. Candidate direction for evaluation: Python backend (Django + DRF or FastAPI; choose by ADR), PostgreSQL as transactional source of truth, optional time-series extension/partitioning after measurement, Redis for cache/queues where justified, background workers for ingestion/calculation, modern TypeScript frontend, Elasticsearch/OpenSearch for Academy search only when justified, object storage for attachments, containerized local development and CI.

Architecture principles:
- Start with a modular monolith and explicit domain boundaries; do not introduce microservices prematurely.
- Separate provider adapters from domain logic.
- Typed APIs, schema validation and versioned contracts.
- Decimal-safe finance calculations and deterministic calculation services.
- Idempotent jobs, retries, dead-letter/error visibility and freshness monitoring.
- Keep secrets outside source control; environment-specific config.
- Automated unit/integration tests, migrations, lint/type checks and dependency scanning.
- Record architecture choices in ADRs.

Environments: local development, CI/test, staging and production. Production deployment, hosting, backups, observability and cost model require approval.

## 6. Delivery roadmap and phase gates

**Phase 0 — Discovery/governance:** approve MVP scope, requirements matrix, open decisions, initial ADRs, data-provider feasibility, repo workflow and test strategy.  
**Phase 1 — Foundation/instrument master:** project skeleton, reproducible setup, CI, auth/profile design, instrument identity and tests.  
**Phase 2 — Market data/fundamentals:** provider adapter, licensed ingestion, corporate actions, freshness/quality, statements and formula registry.  
**Phase 3 — Stock Screener MVP:** typed filter schema, safe query compiler, API, UI/results, templates/saved screens and known-answer tests.  
**Phase 4 — Technical/research views:** company detail, indicator library, charts, signal/rule builder and sourced company research.  
**Phase 5 — Mutual Funds:** scheme master, NAV ingestion, filters, return analytics and comparison.  
**Phase 6 — Portfolio:** accounts/ledger, holdings, P&L, XIRR and privacy controls.  
**Phase 7 — Trading Lab:** strategy schema, backtest engine, metrics, robustness and walk-forward validation.  
**Phase 8 — AI Research:** evidence registry/retrieval, provider abstraction, research workflow and evaluation/safety tests.  
**Phase 9 — Academy/Journal:** LMS authoring, enrollment/progress/quizzes/bookmarks/Elasticsearch and journal analytics.  
**Phase 10 — Hardening/release:** observability, performance, security/accessibility/privacy, backup/restore and release readiness.

No phase gate passes without evidence. See ROADMAP.md and CHECKPOINT.md.

## 7. MVP recommendation

Recommended first release: instrument master and approved EOD market data; limited verified fundamental metrics; value/quality and swing-momentum templates; custom filters; explainable results table; saved screens; company detail with chart/core financials/freshness; watchlists; authentication, admin data-health view and CI.

Defer live/intraday screening until licensed feed feasibility and cost are approved. Mutual funds, portfolio, Trading Lab, AI Research, Academy and Trade Journal remain committed product scope for subsequent releases, not deleted features.

MVP acceptance: licence confirmed; instrument master reconciled; historical EOD loaded; freshness/gaps visible; formulas reviewed and tested; unsafe filters rejected; results reproducible; stale/missing data not treated as zero/current; user data isolated; CI and backup/restore path verified.

## 8. AI-assisted development operating model

Roles:
- Product owner: priorities, open decisions, acceptance and release.
- ChatGPT/Claude reviewer: requirements, architecture critique, task decomposition, code review and validation plan.
- Gemini/Antigravity/Claude Code or other coding agent: repository exploration, implementation, tests and fixes.
- Human validation: financial methodology, data licences, security-sensitive choices and production approval.

Per task: select one issue; read repo instructions; ask agent to inspect and plan; implement small reviewable scope; add tests/docs; run checks; use a second model for high-risk financial/security code; review diff; merge after acceptance; update checkpoint and task tracker.

Do not assume Jio/Gemini bundles include Claude Code, unlimited agents, API tokens or commercial API rights. Verify exact current entitlement, model access, quotas, rate limits, context limits, data handling and renewal terms.

### Master coding-agent prompt
> You are working on Stock Intelligence Platform. Read AGENTS.md, MASTER_BLUEPRINT.md, CHECKPOINT.md, the task issue and relevant ADRs. Preserve Agreed requirements; do not silently change scope or settle open decisions. Inspect code and report task understanding, dependencies, plan, impacted files, risks and tests before editing. Implement only the requested scope. Use secure defaults, decimal-safe calculations, explicit provenance and deterministic business logic. Never fabricate market data, citations or test results. Do not add secrets, unlicensed data, arbitrary SQL from user input, unrelated refactors or unnecessary dependencies. Add tests/docs, run relevant commands and report exact results, changed files, limitations and evidence. Update checkpoint and CSV; do not mark Done until product-owner acceptance.

### Independent code-review prompt
> Review this change as a skeptical staff engineer and financial-systems reviewer. Read the issue, acceptance criteria, ADRs and diff. Prioritize correctness, security, financial formula errors, data lineage, timezone/null handling, corporate actions, look-ahead bias, performance and maintainability. Give actionable findings with severity, file/line, impact, reproduction and fix. Verify tests prove acceptance criteria. Do not invent requirements. Recommend approve, approve with notes or request changes.

### Formula-validation prompt
> Independently validate this financial/technical calculation. Restate formula, units, period, adjustment basis and null/zero behavior. Create hand-calculated fixtures including negative values, zero denominators, missing observations, period boundaries, corporate actions and timezone/session boundaries. Compare expected and actual outputs. Identify ambiguity instead of choosing silently. Do not use model memory as a source for company data.

## 9. Open decisions

Resolve and record in OPEN_DECISIONS.md and ADRs:
1. NSE only vs NSE+BSE.
2. Data vendors/licences for prices, intraday, corporate actions, fundamentals, funds, announcements and news.
3. Live/delayed/EOD promise by module.
4. Backend/frontend/database/search/deployment architecture.
5. Charting library and licence.
6. Metric definitions, TTM, consolidated/standalone and restatements.
7. Historical data depth and granularity.
8. Intraday feed feasibility/cost.
9. Portfolio import scope and future broker integration.
10. AI providers, private-data consent and budget.
11. Hosting/operating budget and tenancy model.
12. Academy content licensing.
13. Legal/compliance review before public launch.

## 10. Definition of Done

A task is Done only when requirements and acceptance criteria are met; code follows repo standards; normal, boundary, invalid and failure tests pass; financial/data outputs have traceable source and methodology; security/authorization implications are tested; UI has loading/empty/stale/partial/error states; docs/config examples are updated; relevant checks actually ran; no secrets or unrelated changes are present; and review/owner acceptance is recorded where applicable.

## 11. Task catalogue and copy-ready task prompt pattern

The detailed task register is TASK_TRACKER.csv. Each task prompt must be used with the task ID and its acceptance criteria. Replace the bracketed fields; do not ask an agent to implement multiple unrelated tasks at once.

> Implement task [TASK ID — TASK NAME] only. Read AGENTS.md, this blueprint, CHECKPOINT.md, TASK_TRACKER.csv and relevant ADRs. Inspect the repository first. Confirm dependencies and identify unresolved decisions. Describe plan, files, tests and risks before editing. Implement the stated acceptance criteria only. Add unit/integration tests, fixtures and docs. Do not fabricate market data; label synthetic fixtures. Use safe parameterized data access, decimal-safe calculations and source timestamps. Run checks and report exact commands/results, changed files, limitations and evidence. Update checkpoint/tracker to Review or In Progress; do not mark Done without owner acceptance.

### Task-specific focus prompts
- **A1 Requirements:** extract agreed/proposed/open requirements; create traceable requirements matrix and identify contradictions/gaps without inventing decisions.
- **A2 ADRs:** prepare decision records for architecture/data/search/deployment choices; compare options, costs, risks and reversibility; leave approval pending.
- **A3 Repository standards:** add contribution guide, PR/issue templates, labels, branch/commit conventions and agent instructions.
- **B1 Domain skeleton:** propose modular monolith boundaries and typed interfaces; scaffold only after ADR approval.
- **B2 Development environment:** create reproducible local setup, configuration examples and health checks; no secrets.
- **B3 CI/tests:** add formatting, lint, type checks, unit/integration test workflow and dependency checks.
- **B4 Auth/profile:** implement secure authentication, user profile and authorization tests; no insecure custom crypto.
- **C1 Instrument master:** design stable IDs and reconciliation for exchange, symbol, ISIN, series, type, listing state and history.
- **C2 Provider adapter:** implement provider interface and source/licence registry; do not integrate an unapproved vendor.
- **C3 Market ingestion:** build idempotent ingestion, normalization, retries, provenance and freshness checks using approved data.
- **C4 Corporate actions:** model splits, bonuses, dividends, rights and adjusted-price methodology with known-answer tests.
- **C5 Data quality:** implement completeness, stale-data, duplicate, outlier and gap monitoring with actionable reports.
- **D1 Statements:** normalize quarterly/annual, standalone/consolidated financial statements and retain source lineage/restatements.
- **D2 Formula registry:** version formulas, units, periods, null/zero rules and independent test fixtures.
- **D3 Metrics/history:** calculate approved fundamentals and valuation history reproducibly; disclose missing inputs.
- **E1 Filter DSL:** define allowlisted typed fields/operators and safe query compiler; reject invalid and injection attempts.
- **E2 Screener API:** implement bounded, parameterized screen execution with explainable matches and reproducible snapshots.
- **E3 Screener UI:** build filter builder/results table, sorting, columns, pagination and loading/empty/stale/error states.
- **E4 Saved screens:** implement private ownership, versioning, clone/edit and template workflows with authorization tests.
- **E5 Alerts:** design later-stage enter/exit alerts, deduplication, throttling and freshness; do not send without consent.
- **F1 Company detail:** build sourced company identity, financial/price detail and data-freshness presentation.
- **F2 Indicators:** implement documented SMA/EMA/RSI/MACD/ATR/ADX/Bollinger/volume calculations with reference fixtures.
- **F3 Charts:** build accessible chart UI with timeframe, overlays, adjustment basis and stale/partial data cues.
- **F4 Rule builder:** compose technical rules and distinguish raw indicator values from signals; validate edge cases.
- **G1 Fund master/NAV:** preserve scheme/plan/option identities and ingest NAV with source/date lineage.
- **G2 Fund analytics:** calculate approved horizon/rolling returns, drawdown and risk metrics with consistent date rules.
- **G3 Fund comparison:** compare like-for-like plans/options and expose benchmark, category and data caveats.
- **H1 Ledger:** implement auditable transactions and corporate-action events; reconcile positions and cash.
- **H2 Portfolio analytics:** calculate holdings, realized/unrealized P&L and cash-flow-aware returns with fixtures.
- **H3 Portfolio UI/privacy:** implement dashboards, access isolation, export/delete and consent controls.
- **I1 Strategy schema:** version strategy rules, parameters, universe, timeframe, sizing and assumptions.
- **I2 Backtest engine:** use point-in-time data; model costs/slippage and prevent look-ahead/survivorship bias.
- **I3 Backtest metrics:** calculate returns, CAGR, drawdown, win rate, payoff, profit factor, expectancy and turnover.
- **I4 Robustness:** implement walk-forward/out-of-sample tests and overfitting warnings.
- **J1 Evidence registry:** store source documents, dates, URLs, retrieval timestamps and permission metadata.
- **J2 AI abstraction:** implement provider/model configuration and versioned prompt registry with privacy controls.
- **J3 Research workflow:** produce cited reports separating facts, calculations, interpretation and unknowns.
- **J4 AI evaluation:** test citation coverage, hallucinations, prompt injection, privacy leakage and reproducibility.
- **K1 LMS content:** implement learning path/course/module/lesson hierarchy and author workflow with content rights metadata.
- **K2 Progress/quizzes:** track enrollment, completion, attempts, scores and last position with authorization tests.
- **K3 Search/bookmarks:** implement bookmarks, notes and Elasticsearch indexing/search with re-index and fallback behavior.
- **K4 Learner experience:** build accessible course navigation, progress and quiz UX.
- **L1 Journal model:** implement private trade journal entries, attachments, risk fields and permissions.
- **L2 Journal analytics:** analyze setup/outcome/risk/rule adherence; test calculations and protect private content.
- **M1 Operations:** add structured logs, metrics, traces and reliable background-job monitoring.
- **M2 Performance:** profile realistic workloads and optimize only measured bottlenecks.
- **M3 Security/privacy/accessibility:** threat-model, test permissions/injection/data lifecycle and remediate scoped findings.
- **M4 Release readiness:** document deployment, backups, restore drill, rollback and incident runbooks; record actual test evidence.
