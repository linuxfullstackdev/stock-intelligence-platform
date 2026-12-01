# Requirements Matrix

This matrix maps the product's agreed capabilities to implementation epics. Detailed definitions and acceptance criteria live in MASTER_BLUEPRINT.md and TASK_TRACKER.csv.

| Requirement ID | Capability | Requirement | Epic / Task | State |
|---|---|---|---|---|
| PRD-001 | Product navigation | Six main areas: Academy, Stock Screener, Trading Lab, Portfolio, AI Research, Trade Journal | A1 | Agreed |
| PRD-002 | Academy | Learning paths, progress tracking, quizzes, bookmarks and Elasticsearch full-text search | K1-K4 | Agreed |
| PRD-003 | Equity screening | Investment/value, swing, intraday, fundamental and technical screening | E1-E5 | Agreed |
| PRD-004 | Fundamental research | Financial statements, metric definitions, valuation and peer analysis | D1-D3 | Agreed capability; metric methodology open |
| PRD-005 | Technical analysis | Indicators, charts and rule/signal builder | F1-F4 | Agreed capability; indicator set proposed |
| PRD-006 | Mutual funds | Scheme discovery, NAV, return analytics and comparison | G1-G3 | Agreed scope |
| PRD-007 | Portfolio | Holdings, transaction ledger, P&L, returns and privacy controls | H1-H3 | Agreed scope |
| PRD-008 | Trading Lab | Strategy definition, historical backtesting and performance analysis | I1-I4 | Agreed scope |
| PRD-009 | AI Research | Evidence-backed stock/company research and comparison | J1-J4 | Agreed scope |
| PRD-010 | Trade Journal | Thesis, entry/exit, risk, review and analytics | L1-L2 | Agreed scope |
| PRD-011 | Data provenance | Source, timestamps, freshness and licensing metadata | C2-C5 | Required platform-wide control |
| PRD-012 | Financial correctness | Decimal-safe calculations, formula registry, corporate actions and no-look-ahead backtests | D2,C4,I2 | Required platform-wide control |
| PRD-013 | Security/privacy | User isolation, secrets management, consent and data lifecycle | B4,H3,J2,M3 | Required platform-wide control |
| PRD-014 | MVP sequencing | Start with instrument master, approved EOD data, verified fundamentals, screener, stock detail and watchlists | Phase 0-4 | Proposed MVP |
| PRD-015 | Market coverage | NSE-only or NSE+BSE | A2 / decision register | Open decision |
| PRD-016 | Data provider | Licensed provider, coverage, latency, cost and redistribution rights | C2 / decision register | Open decision |
| PRD-017 | Technology stack | Backend, frontend, database, jobs, cache, search and deployment | A2 / decision register | Open decision |
