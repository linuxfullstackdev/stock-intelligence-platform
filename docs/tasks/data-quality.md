# C5 Data quality and freshness monitoring (`SIP-25`)

Jira: https://linuxfullstackdev.atlassian.net/browse/SIP-25
Requirements: `REQ-058`, `REQ-073`. Builds on C2, C3 and C6.
The lead writes all of this module: it adds schema and works directly on stored prices.

## Goal
Show every day which stored prices are missing, old or suspicious. It only reports. It never
changes, fills or deletes a price.

## Limits approved by the owner (2026-12-28)
| Check | Rule |
|---|---|
| Trading day | At least half of the active securities have a price that day |
| Out of date | No price for the latest trading day by 10:00 India time the next day |
| Missing days | A trading day without a price between a security's first and latest price |
| Short days | 15-minute feed only: a trading day with fewer than 25 bars |
| Large moves | A close more than 20% above or below the previous close. Exactly 20% is allowed |

How they are applied:
- "Active securities" for a day are the currently active ones whose first stored price is on or
  before that day. Otherwise newer listings would hide older trading days.
- Each feed is counted on its own, and a day counts if either feed reaches half. So one feed
  stopping cannot hide the day from its own report.
- Prices for days not yet due are left out of the whole report. The report reads one snapshot, so
  prices downloaded while it runs wait for the next one.
- The previous close is the previous stored bar of the same feed, even across a gap.
- A security with no stored price at all is listed as never priced, not as out of date.
- Only the newest revision of a bar is checked. Corrected bars are counted.
- Duplicates cannot be stored: the database key forbids them, and C3 rejects a response that repeats
  a candle and lists that failed run.

## When and where
- The general worker checks every 30 minutes and writes one report per approved feed per day, from
  10:00 India time. It runs in PostgreSQL, so prices are compared as exact `NUMERIC`.
- `data_quality_reports` keeps the totals. `data_quality_issues` keeps each security's findings with
  every date, for reports of the last 7 days.
- `GET /api/v1/market_data/data-quality/{source_id}` returns the newest totals and
  `/{source_id}/issues` the findings. Neither returns prices. Both need an admin, and for a
  `PERSONAL_ONLY` source the one who approved it.

## Known limits
- If both feeds stop, no new trading day is seen, so no security is marked out of date. The report's
  `weekdays_since` (weekdays since the latest trading day) then grows. Holidays also raise it.
- On a special short session, such as Diwali trading, every security has a short day.
- A large move can be real, or a split or bonus. C4 will explain those.
- Thinly traded securities will show many missing and short days.
- Securities no longer active are not checked.

## Acceptance
From `backend/`, with `SIP_TEST_POSTGRES_URL` set: `pytest`, `ruff check src tests`,
`ruff format --check src tests` and `mypy src` pass. The checks need PostgreSQL.

## Out of scope
Fixing or refetching prices, alerts by email, any screen, and fundamentals or fund data.
