# C3 Market-data ingestion pipeline (`SIP-23`)

Jira: https://linuxfullstackdev.atlassian.net/browse/SIP-23
Requirements: `REQ-055`, `REQ-073`. Decision: ADR-003. Builds on C1 (`SIP-21`) and C2 (`SIP-22`).
The lead writes all of this module, because data ingestion and schema are not delegated.

## Goal
Download daily and 15-minute prices from the approved source and store them so that repeating a
download changes nothing, a correction never erases the old value, and every bar can be traced.

## Storage
| Table | Holds | Rule |
|---|---|---|
| `ingestion_runs` | One row per started download: dates covered, counts, any error | Failed runs stay listed |
| `raw_price_payloads` | Each provider response exactly as received | Never updated; identical ones kept once |
| `price_bars_eod` | Daily bars by India trade date | Hypertable, 1-year chunks |
| `price_bars_intraday_15m` | 15-minute bars by UTC start time | Hypertable, 1-month chunks |

- Chunks older than 90 days are compressed. Prices are `NUMERIC` with no fixed scale, so they are
  stored exactly as sent.
- Bars are append-only. A changed value becomes a new `revision` and reads return the newest. An
  identical value adds nothing.
- A source with a retention limit is refused, because deleting on time is not built. Upstox has
  none recorded.
- The raw response is saved before it is checked, so rejected data can be inspected.
- One response with any unusable candle stores no bars from that response.

## The scheduled job
- Celery Beat starts it every 30 minutes, for active NSE equities, ETFs and REITs/InvITs that have
  an ISIN. After 20 minutes it finishes the current request, records the dates covered, and the
  next run continues from there. That last request may still wait for the provider's rate limit.
- A security refused before anything is requested, for example because the source was just revoked,
  is written to the worker log and gets no run row.
- First run: 3,653 days of daily and 730 days of 15-minute history (settings). Later runs fetch up
  to yesterday, India time, and repeat the last 7 days to pick up corrections. A security already
  up to date is not requested again until the next day, so a correction can take a day to arrive.
- A security that fails 3 times in a day is left until the next day. Five failures in a row, or a
  revoked source, stop that feed for the run.
- It is off until `SIP_PRICE_INGESTION_ENABLED=true`.
- One process only: the `celery-ingestion` container runs a single process, and a database lock
  stops a second job from running. The rate limiter is kept in memory, so restarting the container
  forgets the last 30 minutes of requests.

## Who may see prices
- C3 adds no endpoint that returns prices. `MarketDataService.get_bars` is the only read.
- A `PERSONAL_ONLY` source is shown only to the admin recorded as having approved it. Everyone else
  is refused, admins included. A source that is not approved shows nothing, stored data included.
- `GET /api/v1/market_data/ingestion-runs` lists runs and errors for admins. It has no prices.

## Known limits
- The job has nothing to fetch until the NSE security list is loaded (C6, `security-list.md`).
- Prices are requested by today's ISIN. For Kotak Mahindra Bank and Bajaj Finance, whose ISINs
  changed with a split, Upstox returned daily history from before the change (2026-12-29).
- Bars carry adjustment basis `UNCONFIRMED`. For anything calculated, use `get_series` (C4,
  `corporate-actions.md`), which also decides when a whole history is downloaded again.
- An empty answer counts as success. Finding missing days is C5.

## What the first real test showed (2026-12-29)
Five large shares, tested on the owner's computer. No vendor data is kept in the repository.
- Some older daily candles (up to 30 November 2018 in the samples) are stamped 09:15, 09:51, 09:56
  or 10:24 instead of midnight. A daily bar now stands for its India date, whatever whole minute is
  stamped. The original time is kept as the source time.
- The special session on Sunday 8 November 2026 has 15-minute candles from 14:20 to 15:20. Starts
  on a 5-minute mark are now accepted, if all candles of that day are multiples of 15 minutes apart.
- Daily prices run smoothly across Kotak's 1:5 split (14 January 2026), and the Bajaj Finance
  (June 2025), HDFC Bank (August 2025) and Reliance (October 2024) events, so they are already
  adjusted. Upstox's own records confirm only the Kotak date; the other three come from general
  knowledge and need a source in C4. Dividends and 15-minute prices were not checked.
- Upstox sometimes sends one day twice: the real candle and one with no trades at a wrong price. The
  candle with trades is kept. Two with trades, or two without, are still refused.
- After 277 requests in 11 seconds, Upstox's firewall blocked the connection for 10 minutes, far
  below the published 500 a minute. Requests are now limited to one a second (migration
  `20261229_0008`), and a job stops as soon as Upstox asks for a pause of more than 10 seconds.
  One a second is our own cautious choice, not a published figure. A pause given as a clock time
  instead of seconds also stops the job, on purpose; the next job tries again.
- So a full first download (about 100,000 requests at 10 years daily and 2 years of 15-minute
  prices) needs about 2 days of running at up to 20 minutes in every 30.
- So a future split changes past prices. The 7-day overlap cannot repair older bars: C4 must fetch
  a share's whole history again after each split or bonus.
- Upstox's corporate-actions records covered only about the last year, so they cannot supply older
  events.

## Acceptance
From `backend/`, with `SIP_TEST_POSTGRES_URL` set: `pytest`, `ruff check src tests`,
`ruff format --check src tests` and `mypy src` pass. The scenarios in
`tests/test_price_ingestion.py` run on both SQLite and TimescaleDB. Nothing calls Upstox.

## Out of scope
Loading the security list, adjusted prices (C4), gap and outlier reports (C5), today's prices, any
endpoint or screen that shows prices.
