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
- No real securities are loaded. The instrument master holds none until a source for the NSE
  security list is connected, so the job finds nothing to fetch.
- Prices are requested by today's ISIN. Whether Upstox returns history from before an ISIN change
  is unknown.
- Bars carry adjustment basis `UNCONFIRMED` and must not be used for returns (C4).
- An empty answer counts as success. Finding missing days is C5.

## Acceptance
From `backend/`, with `SIP_TEST_POSTGRES_URL` set: `pytest`, `ruff check src tests`,
`ruff format --check src tests` and `mypy src` pass. The scenarios in
`tests/test_price_ingestion.py` run on both SQLite and TimescaleDB. Nothing calls Upstox.

## Out of scope
Loading the security list, adjusted prices (C4), gap and outlier reports (C5), today's prices, any
endpoint or screen that shows prices.
