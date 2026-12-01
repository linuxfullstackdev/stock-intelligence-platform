# Open Decisions

These questions require product-owner approval. AI agents must not silently choose answers.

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

## Decision process
For each decision, create an ADR or decision record with context, options, costs/risks, recommendation, owner approval and date. Link the ADR from the relevant task and update this register. Dependent implementation tasks remain Blocked until the required decision is recorded.
