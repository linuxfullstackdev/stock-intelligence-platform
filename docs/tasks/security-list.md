# C6 NSE security list from Upstox (`SIP-65`)

Jira: https://linuxfullstackdev.atlassian.net/browse/SIP-65
Requirements: `REQ-020`, `REQ-054`, `REQ-055`. Builds on C1, C2 and C3 (`SIP-23`).
The lead writes all of this module, because data ingestion and schema are not delegated.

## Goal
Fill the instrument master with the real NSE securities, so that C3 has something to download.

## Source
- `https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz`, refreshed at about
  06:00 India time. It is public, so the API token is never sent.
- Registered as `upstox_instruments`, `PENDING` until an admin approves it. Upstox states no
  separate terms for the file, so its API usage policy and standard limits are applied.
- The file has no date of its own. The server's `Last-Modified` date is used, and a file without
  one is refused.

## Which securities
Upstox gives no field for the kind of security. Both the NSE series and the ISIN must agree:

| Kind | NSE series | ISIN prefix | ISIN characters 8-9 |
|---|---|---|---|
| Share | `EQ`, `BE`, `BZ`, `SM`, `ST`, `SZ` | `INE` | `01` |
| ETF | `EQ`, `BE`, `BZ` | `INF` | any |
| InvIT | `IV`, `ID` | `INE` | `23` |
| REIT | `RR`, `RT` | `INE` | `25` |

- Series meanings: https://www.nseindia.com/static/market-data/legend-of-series
- The ISIN type codes come from a community dataset, not an official table:
  https://git.captnemo.in/nemo/india-isin-data. Check them against the first real load.
- Anything else (bonds, gold bonds, closed-end funds, partly paid shares, bad rows) is skipped and
  counted by series, never guessed. Indices are not loaded.

## Loading
- The C3 job loads the list before fetching prices: once a day after 07:00 India time, or at once
  if it was never loaded. A first load before 07:00 may get the previous day's file, so the list is
  loaded again after 07:00. It has the same on/off setting and lock.
- C1's reconciliation applies the list, so IDs never change and conflicts are not applied.
- A security missing from the file is reported, never treated as delisted.
- A file over 120 MB unpacked, or with over 50,000 securities, is refused to protect memory.
- A damaged, empty, undated or older file changes nothing. After 3 failures in a day it waits for
  the next day. Known securities keep getting prices. A revocation during the download also stops it.
- `security_list_runs` keeps the counts of each load, and up to 200 conflicts and 200 missing.
  The file itself is not kept; C1 stores a fingerprint of the rows.

## Who may see it
Upstox's policy forbids showing its data to others, and this list is its data. Once the source has
been approved, all signed-in instrument endpoints and
`GET /api/v1/market_data/ingestion-runs/security-list` work only for the admin who approved it.
After a revocation they work for nobody.

## Known limits
- Delisted companies are not in the file, so backtests need another source for them (`REQ-039`).
- When a share moves between series, for example `EQ` to `BE`, the old listing stays open and is
  reported as missing.
- Suspended securities are in a separate Upstox file that is not read.

## Acceptance
From `backend/`, with `SIP_TEST_POSTGRES_URL` set: `pytest`, `ruff check src tests`,
`ruff format --check src tests` and `mypy src` pass. Nothing calls Upstox.
