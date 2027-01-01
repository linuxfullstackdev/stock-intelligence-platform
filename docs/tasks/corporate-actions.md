# C4 Splits, bonuses and adjusted prices (`SIP-24`)

Status: approved by the owner on 2027-01-01, all six decisions and the formulas. Being built.
Jira: https://linuxfullstackdev.atlassian.net/browse/SIP-24
Requirements: `REQ-021`, `REQ-028`, `REQ-055`, `REQ-062`. Decision: ADR-004 section 2.2.
Builds on C1, C2, C3 and C5. The lead writes all of this module: schema, ingestion and formulas.

## Goal
Give charts and indicators prices that are comparable across splits and bonuses, never adjust
twice, and say so plainly when that cannot be confirmed.

## What was measured (29 December 2026 to 1 January 2027)
| Question | Result |
|---|---|
| Are daily prices already adjusted? | Mostly. In a random sample of 400 companies, 14 splits and bonuses were recorded in the last year and 13 could be checked: 12 adjusted, 1 not |
| Which were missed? | Four found in the last year: SBCL (bonus 2:1), ANLON (bonus 2:5), IDEALTECHO (bonus 1:1), DHARIWAL (split, face value 10 to 2) |
| Are 15-minute prices treated the same? | Yes in a sample of 105 shares: the day's high matched the daily one within 3% on all but 1 of 41,630 share-days. Three recorded events were also checked directly |
| Are the records complete? | No. INDIAGLYCO fell to 0.20 of its price on 2 September 2026 with no split, bonus or rights issue listed. The records reach back about a year |
| Are future events listed? | None seen among 264 events in the sample |
| How many shares have a large overnight jump? | About 280 in ten years, counting an open below 0.79 or above 1.27 times the previous close. Some are real moves, demergers or relistings |

Replies on the Upstox forum, by people who write on its behalf but carry no visible staff label:
- Splits and bonuses are adjusted, and volume is scaled by the same factor. Dividends are not.
- They contradict each other on rights issues and demergers (1 and 13 December 2026). In our data,
  prices of 8 shares still fell by more than 21% on the date of a recorded rights issue.
- There is no source of unadjusted prices, and the method is not published.
  ([13082](https://community.upstox.com/t/does-upstox-historical-candle-data-v3-api-provides-adjusted-closing-prices/13082),
  [18970](https://community.upstox.com/t/corporate-actions-api-coverage-historical-price-volume-adjustments-and-fundamentals-data-use-ticket-9979837/18970),
  [19227](https://community.upstox.com/t/historical-candle-api-v3-corporate-action-adjustments-volume-accuracy-and-nse-ohlcv-discrepancies/19227))

## Decisions approved by the owner (2027-01-01)
1. **Check every event, and adjust only what Upstox missed.** This replaces "treat Upstox's prices
   as already adjusted", which the measurements disproved.
2. **Daily check.** Stored prices are checked every day for every share, which needs no extra
   requests. Upstox's records are read at once for a share that looks changed, and for every share
   once a week (about 11 minutes a weekday; all shares daily would take about 55). A small bonus
   that Upstox neither adjusted nor made visible can therefore go unnoticed for up to a week.
3. **Unexplained jumps.** If an open is below 0.80 or above 1.25 times the previous close and no
   split or bonus explains it, prices before and after are not treated as comparable until the owner
   records the event, with a link to its source, or marks the move as real.
4. **Rights issues and demergers are recorded but not adjusted.** ADR-004 covers splits and bonuses
   only. A large fall on such a date is handled like an unexplained jump.
5. **Dividends are stored, never applied to prices.** Total return needs its own formula and a
   longer dividend history, so it is a later decision.
6. **Unadjusted prices cannot be offered**, although ADR-004 asks to keep them, because Upstox has
   none. What was downloaded is always kept. Approving this records the exception in ADR-004.

## Formulas (version `split-bonus-1`)
All use exact `Decimal`. Multiply by the numerator first and divide last. Nothing is rounded before
display, except volume. `F` is the price factor of one event and always greater than 0.

| # | Name | Formula | Unit |
|---|---|---|---|
| 1 | Split or consolidation | `F = new face value / old face value` | none |
| 2 | Bonus `A:B` (A new shares for every B held) | `F = B / (A + B)` | none |
| 3 | Several events on one ex-date | `F = F1 x F2 x ...` | none |
| 4 | Adjusted open, high, low, close | `price x product of F` | INR per share |
| 5 | Adjusted volume | `volume / product of F`, `ROUND_HALF_UP` to a whole share | shares |

- The product in 4 and 5 covers the events with state `NOT_ADJUSTED` whose ex-date is **after** the
  bar's India date. A bar on the ex-date is never changed by that event. With no such event the
  product is 1 and the stored value is returned.
- Upstox writes a split as `new:old` (`2:10` is face value 10 to 2) and a bonus as `A:B`. Both
  readings match the falls seen in DHARIWAL and SBCL. If the ratio is missing, malformed, zero, or
  disagrees with the event's own description, the event is stored as unusable and its state is
  `UNCLEAR`. A consolidation has not been seen yet, so its first case needs the owner's check.

### Has Upstox adjusted this event?
Each ex-date is tested for each feed, with `F` from formula 3. Both tests need a full download that
started on or after the ex-date, so that all prices are on one scale. Until then the state is
`PENDING`. "`x` within p% of `y`" means `abs(x - y) <= p/100 x y`, limits included.
A missing, zero or negative input gives `UNCLEAR`, never an error or a guess.

**Test A, exact, for new events.** Take up to 5 days before the ex-date that were first downloaded
before it, and download them again on or after it. `q = median(new close / old close)`.
1. If `F` is within 5% of 1, the two cannot be told apart safely: `UNCLEAR`. Stop, without test B.
2. `q` within 2% of `F`: `ADJUSTED`. Within 2% of 1: `NOT_ADJUSTED`.
3. Otherwise, or without at least 3 such days, use test B. Step 1 applies to test B as well.

**Test B, for past events.** `r = first open on or after the ex-date / last close before it`.
- `a = max(r, 1/r)` is the distance from "adjusted"; `u = max(r/F, F/r)` from "not adjusted".
- The smaller one wins if it is at most 1.20 and the larger is at least 1.10 times the smaller.
  Otherwise `UNCLEAR`.
- The bars are the nearest ones, across weekends and holidays, at most 10 calendar days from the
  ex-date on each side. If either is missing, as in a long halt, the state is `NO_BARS`.

`PENDING`, `UNCLEAR` and `NO_BARS` are unsettled: no factor is applied and prices before the ex-date
are not treated as comparable. The owner can settle one with a reason and a source link.

`NOT_ADJUSTED` events are tested again after each full download, because Upstox may correct them
later. Once it does, the state becomes `ADJUSTED` and our factor is no longer applied.

### Worked examples (they become the tests; all numbers invented)
| Case | Working | Result |
|---|---|---|
| Split 10 to 2, not adjusted | `F = 2/10`; 500 x 2 / 10; 1,000 x 10 / 2 | 100; 5,000 shares |
| Bonus 2:1, not adjusted | `F = 1/3`; 300 x 1 / 3; 100 x 3 | 100; 300 shares |
| Bonus 2:5, not adjusted | `F = 5/7`; 140 x 5 / 7; 500 x 7 / 5 | 100; 700 shares |
| Split 10 to 2 and bonus 2:1, same day | `F = 1/5 x 1/3 = 1/15`; 1,500 / 15 | 100 |
| Consolidation, face value 1 to 10 | `F = 10`; 5 x 10; 1,000 / 10 | 50; 100 shares |
| Bonus 1:1 in March, split 10 to 2 in June | February `1/2 x 1/5`: 1,000 / 10. April `1/5`: 500 / 5 | 100; 100 |
| Same split, already adjusted | product is 1 | Stored value unchanged |
| Volume rounding, bonus 2:5 | 3 x 7 / 5 = 4.2; 4 x 7 / 5 = 5.6 | 4; 6 shares |
| Test B, bonus 2:1, close 300, open 104 | `r` = 0.3467, `a` = 2.885, `u` = 1.040 | `NOT_ADJUSTED` |
| Test B, bonus 2:1, close 100, open 104 | `r` = 1.04, `a` = 1.040, `u` = 3.120 | `ADJUSTED` |
| Test B, bonus 1:10, close 100, open 95 | `F` = 0.9091, `a` = 1.053, `u` = 1.045, 1.007 apart | `UNCLEAR` |
| Test A, bonus 1:1, old 200, new 100 | `q` = 0.5 = `F` | `ADJUSTED` |
| Test A, bonus 1:1, old 200, new 200 | `q` = 1 | `NOT_ADJUSTED` |
| Any test, bonus 1:24 | `F` = 24/25 = 0.96, within 5% of 1 | `UNCLEAR` |

## What a reader of prices gets
`get_series` returns adjusted prices and is the one to use for charts and calculations. `get_bars`
still returns values as received. Those are never called "unadjusted", because Upstox has usually
adjusted them already. `get_series` adds:
- `adjustment_basis`: `SPLIT_BONUS_ADJUSTED` if every known event in the range is settled and no
  unexplained jump is in it, otherwise `UNCONFIRMED`.
- `comparable_from`: the first day after the latest unsettled event or jump, or `None` if no price can
  be used. Indicators and returns may use only prices from that day (`comparable_bars`) and return
  `None` before it. Charts show all prices and mark the break. An unsettled event after the range
  counts too, because it affects the scale of every earlier price.
- `records_from`: the first day covered by event records: 330 days before the first successful read.
  Records went back 349 days for Kotak; the depth is not published, so a little less is claimed.
  Before it, only jumps can be detected, so
  an older small bonus that Upstox missed would stay hidden. Screens must show this limit.
- The events and formula version used, so every adjusted number can be traced.

## Storage
| Table | Holds | Rule |
|---|---|---|
| `corporate_actions` | Kind, ex-date, ratio or amount, source, source link, raw record, times | A corrected record is a new row; the old one is marked withdrawn, not deleted |
| `corporate_action_reads` | Each request for records, with any error | Kept |
| `corporate_action_checks` | Each test per ex-date and feed: numbers used, result, formula version, time | Append-only; the newest counts |
| `price_breaks` | Unexplained jumps in daily prices | Worked out again after each download |
| `price_move_answers` | The owner's answers on jumps, with the reason | All kept; the newest counts |
| `history_refreshes` | Full downloads asked for: share, feed, reason, requested and finished times | Kept |

Stored price bars are never changed. Adjusted prices are worked out when read and not stored.
A dividend keeps its amount per share as announced, with no adjustment for later splits.

## Downloading again
- After each trading day, C3 downloads the new day together with the 7 days before it. A share
  already up to date is not requested again, so this check runs once per new trading day. If at least
  3 repeated days changed by the same ratio (within 1%), more than 2% away from 1, Upstox has
  rewritten the history. One day is enough if it lies before a recorded event and changed by that
  event's `F` (within 2%). Small one-day corrections, such as the 11 seen so far, do not count.
- That, or a newly recorded split or bonus, adds a row to `history_refreshes` for both feeds: about
  27 requests per share. **C4 changes `next_range`** to count only runs that started after the newest
  request for that share and feed. Today it would answer "up to date" and download nothing. A run
  already in progress when the request is made does not count either.
- **No mixed prices.** C3 saves each response as it arrives, so old and new scales can be stored side
  by side for a while. The request row is therefore written in the same transaction as the bars that
  revealed the change, before anyone can read them. While a request is open, `get_series` for that
  feed applies no factor, reports `UNCONFIRMED`, and sets `comparable_from` to `None`. So charts can
  show the prices with a warning, but no indicator or return uses them.
- A request closes only when successful runs started after it cover the whole history without a gap
  and the event tests have run on the result, in one transaction. A failed or interrupted download
  leaves it open, and the next job continues.
- A past event needs no new download when all stored prices were fetched on or after its ex-date.
- If Upstox leaves out a day that was stored earlier, that day kept its old scale. After a rewrite,
  prices up to and including that day are not comparable, until a later full download has it.
- The state is read before and after the prices. If it changed in between, nothing is comparable.
- Jumps are looked for in the adjusted result, so a price adjusted twice would show up as a jump.
- Settled events are tested again only after a full download. The owner's answers also last until
  then. An answer that a jump was real holds only while the jump keeps its size (within 5%).
- Changed bars become new revisions, as in C3.

## Source and access
- New source `upstox_corporate_actions`, `PERSONAL_ONLY`, at 1 request a second and off until the
  owner approves it. It runs inside the existing price job, so all feeds share one request limit.
- Each 30-minute job reads at most 150 securities before the prices. One that failed waits a day.
- A record that disappears within 300 days of its ex-date is withdrawn.
- An invalid answer changes nothing and is listed as a failed read. An empty answer is stored as
  "none listed" and never as proof that no event happened.
- Admin endpoints list events, checks and open jumps, and record the owner's answers. They follow
  `require_viewer`, like prices, and each answer is written to the security log.

## Tests
Every worked example, plus:
- Factor boundaries: exactly 1.20, 1.10, 0.80 and 1.25; zero, negative, missing and malformed ratios.
- A bar on the ex-date, the day before, and across a holiday or a long trading halt.
- Upstox adjusts late: our factor stops applying, and no moment gives a double adjustment.
- Reads during a full download, after it fails and after it is interrupted: never a usable series.
- The ordinary 7-day repeat brings in the new scale: reads are blocked from the same commit.
- `REQ-028`: a synthetic unadjusted split makes a moving average return `None`, not a wrong number.
- Repeating a download adds no event, check or bar. Another user cannot read any of it.
- PostgreSQL and SQLite, as in C3. Fixtures are `SYNTHETIC`. Nothing calls Upstox.

Before release, the last year's recorded events are checked on real prices and the totals reported,
without storing vendor data in the repository.

## Independent review of this spec (ChatGPT, 1 January 2027)
It recomputed every example then listed and agreed with them. It raised 3 High and 3 Medium
findings: order of the rules in test A, mixed prices during a full download, `next_range`, when the
7-day repeat runs, the wording "unadjusted", and missing inputs in test B. All are addressed above.
The last two examples and the `PENDING` state were added afterwards.
A second review found those six resolved and one High point left: ADR-004 asks for unadjusted
prices. Only the owner can settle that, as decision 6.

## Independent review of the code (ChatGPT, 1 January 2027)
It raised 2 High and 1 Medium finding, all fixed: an invalid price in test A now gives `UNCLEAR`, a
day left out of a full download is noticed, and downloads, checks and answers share one lock.

## Out of scope
Total return, rights and demerger factors, mergers, portfolio lots (H2), any screen, the change
since yesterday (F1), and the 14 shares C3 refuses because of unusable candles.

## Acceptance
The owner has approved the decisions and formulas. All tests and the usual checks pass, and the
ChatGPT review with the formula-validation prompt has no open high-severity finding.
