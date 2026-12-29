# C7 Today's prices, refreshed every 15 minutes (`SIP-66`)

Jira: https://linuxfullstackdev.atlassian.net/browse/SIP-66
Requirements: `REQ-055`, `REQ-056`. Decisions: ADR-001, ADR-004. Builds on C2, C3 and C6.
The lead writes all of this module, because data ingestion and schema are not delegated.

## Approved by the owner (2026-12-29)
1. In market hours, refresh every 15 minutes the latest price and the day's open, high, low and
   volume of every security. Today's 15-minute candles load only for a share that is opened.
2. A price is old after more than 30 minutes of market time without an update.
3. Only the newest figures are kept. The permanent record is the completed-day download (C3).

## What was measured (2026-12-29, 09:27 to 09:32)
- One request takes 500 securities, so all 3,654 need 8 requests and about 10 seconds.
- The last trade was typically 3 seconds old when received, at most 6, for five large shares.
- Today's candles need one request per security: about an hour for all, at one request a second.
- The last price can be slightly outside the day's high and low (3 of 2,966). It is kept as sent.
- A security that has not traded today comes with its last price repeated as day figures. Those are
  dropped, so open, high, low and volume are empty. Eight had never traded and get no price.

## How it works
- Source `upstox_latest`, off until an admin approves it. It uses `SIP_PRICE_INGESTION_ENABLED`.
- One refresh per quarter hour from 09:15 to 15:45 India time. The one at 15:45 catches the day's
  final figures, also later in the evening if the computer was off. A failure waits 5 minutes.
- The history download checks between two securities whether a refresh is due, so both stay in one
  process and inside one request limit. When no download runs, a 5-minute check does it.
- If Upstox asks for a long pause, the refresh and the history download both stop.
- One unusable quote is counted and skipped. An unusable response changes nothing.
- It runs every day, because special sessions can fall on a weekend.

## Who may see it
`GET /api/v1/market_data/latest-prices` (1 to 100 `instrument_id`) and `/latest-prices/refreshes`
are for the admin who approved the source, like every `PERSONAL_ONLY` source.

Each price has the time of its last trade, the time it was fetched, `day_unfinished` and `is_old`.
The tier is `DELAYED_15M`, because a shown price can be 15 minutes behind. These prices are never
stored with, or read as part of, the daily or 15-minute series.

## Known limits
- Exchange holidays are not known. On a holiday the refresh runs and finds no new trades.
- An evening special session is seen only by the refresh after 15:45, which is not repeated.
- In a weekend special session prices are refreshed, but never marked old, because market hours are
  counted on weekdays only.
- Raw responses are not kept, because only the newest figures are.
- The change since yesterday is not calculated. It is a formula and needs C4 for splits.

## Still to do in C7
Today's 15-minute candles for an opened share. The share page (F1) is not built, so this is a
second step.

## Acceptance
`tests/test_latest_prices.py` and the usual backend checks pass, on SQLite and PostgreSQL.
