# ADR-001: Product Model, Exchange Universe, Freshness & MVP Scope

- **Status:** Proposed for Owner Approval (`2026-12-03` alignment review input; pending [SIP-15](https://linuxfullstackdev.atlassian.net/browse/SIP-15) PR acceptance)
- **Date:** 2026-12-03
- **Addresses:** [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md) `#1`, `#4`, `#7`, `#11`; [REQUIREMENTS_MATRIX.md](../planning/REQUIREMENTS_MATRIX.md) `REQ-008`, `REQ-030`, `REQ-041`, `REQ-058`, `REQ-059`, `REQ-078`, `REQ-079`, `REQ-100`, `REQ-103`
- **Gates Tasks:** `B4`, `C1`, `C2`, `C3`, `D2`, `E1`–`E4`, `F1`–`F3`, `H1`–`H3`, `I2`, `L1`, `M3`, `M4`

---

## 1. Context

Phase 1–3 architecture depends heavily on four tightly coupled scope questions:
1. Who uses the initial release (`Personal tool` vs `Multi-user commercial SaaS`)?
2. Which Indian stock exchange(s) ship first (`NSE` vs `NSE + BSE`)?
3. Does MVP carry `EOD` only or include `15-min` delayed intraday quotes/bars?
4. What historical depth (`years of EOD` / `intraday`) and Phase 3 fundamental ratio breadth should ship in the initial Screener MVP?

Additionally, [requirements-matrix.md](../requirements/requirements-matrix.md) (`PRD-001`–`PRD-017`) and [REQUIREMENTS_MATRIX.md](../planning/REQUIREMENTS_MATRIX.md) (`REQ-001`–`REQ-106`) created ambiguity over which baseline governs Phase 1–10 implementation (`REQ-100`).

---

## 2. Decision

1. **Product Model & Tenancy (`OPEN_DECISIONS` #11):** Launch initial releases as a **personal-first deployment**, while structuring database schemas (`user_id` ownership columns, strict row-level query scoping), JWT/session auth (`B4`), and RBAC roles so upgrading to multi-user SaaS later requires no breaking schema rewrite.
2. **Exchange Universe (`OPEN_DECISIONS` #1):** Start with **`NSE`** (`equities`, `ETFs`, `indices`) in MVP. Use opaque immutable internal `instrument_id` (`UUID`/`BIGINT`) primary keys paired with `ISIN` and versioned `(exchange, symbol, series)` identifier mappings (`C1`) so adding `BSE` later maps cleanly onto existing `ISIN`s.
3. **Freshness Promise & Intraday Scope (`OPEN_DECISIONS` #4, `REQ-078`, `REQ-079`):** Include **both `EOD` and `15-min` delayed intraday bars/quotes** in the initial MVP, explicitly labeled with separate `freshness_tier` (`EOD`, `DELAYED_15M`, `SYNTHETIC`) and `as_of_timestamp` (`IST`) metadata and never mixed silently (`REQ-056`). Sub-minute / real-time tick streaming remains deferred post-MVP until licensed live feed cost/feasibility is approved.
4. **Historical Depth & Screener MVP Breadth (`OPEN_DECISIONS` #7, `REQ-103`):**
   - Target **`10+ years` of daily `EOD` bars** (retaining delisted & renamed equity histories where sourced to avoid survivorship bias) and **`1–2 years` of `15-min` intraday bars**.
   - Deliver the **full multi-year ratio suite (`25+` metrics including `3Y`/`5Y`/`10Y` CAGR, working capital ratios, and transparent `Piotroski`/`F-score`-style composites)** in Screener MVP (`Phase 3`), exposing exact component weights and missing-input diagnostics (`REQ-025`).
5. **Canonical Phase 0 Baseline (`REQ-100`):** Designate [REQUIREMENTS_MATRIX.md](../planning/REQUIREMENTS_MATRIX.md) (`REQ-001`–`REQ-106`) as the canonical requirements matrix and [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md) (`14` items) as the canonical decision register; preserve [requirements-matrix.md](../requirements/requirements-matrix.md) untouched for audit traceability.

---

## 3. Options Considered

| Decision Area | Alternative Not Chosen | Reason for Selected Option |
|---|---|---|
| Product model | Multi-user commercial SaaS from MVP | Commercial SaaS forces commercial data redistribution contracts, billing, multi-tenant support, and upfront SEBI/DPDP legal clearance (`#3`, `#14`) before validating core workflows. Personal-first with user-scoped schema keeps auth/isolation clean while unblocking Phases 1–9. |
| Exchange coverage | `NSE + BSE` simultaneously in MVP | Dual-exchange launch immediately adds corporate-action deduplication, cross-exchange liquidity/OHLC discrepancy rules, and twice the provider QA burden. Multi-exchange `ISIN` schema captures `BSE` cleanly later. |
| Intraday freshness | Strict `EOD`-only MVP (deferred in `MASTER_BLUEPRINT` Sec 7) | Owner explicitly selected `15-min` delayed intraday in MVP so swing/intraday screeners (`VWAP`, relative intraday volume) are usable early without paying real-time exchange tick fees. |
| Screener ratio breadth | Minimal `8` or `16` metric MVP | Owner opted to invest upfront in `D2` (`Formula Registry`) to ship the full `25+` ratio & multi-year CAGR suite in Phase 3 MVP, reducing rework across `D2`, `E1`, and `F1`. |

---

## 4. Consequences, Costs & Risks

- **Operational & Vendor Dependency:** Including `15-min` delayed intraday in MVP increases data-source complexity in `C2`/`C3` (requires intraday backfill/polling schedules during NSE market hours `09:15–15:30 IST` and strict `EOD` vs `DELAYED_15M` partition hygiene).
- **Schedule / Effort Impact:** Full `25+` ratio suite expands `D2` (`Formula Registry`) and fixture testing scope before `E1`–`E3` complete.
- **Mitigation:** Separate `EOD` ingestion (`C3` milestone 1) from delayed intraday ingestion (`C3` milestone 2) behind `ProviderAdapter` contracts so screener UI/DSL can be tested cleanly against deterministic labeled fixtures while vendor feeds are onboarded.
- **Reversibility:** High. Multi-exchange `BSE` rows, multi-user SaaS onboarding, and real-time websockets can all be enabled additively without breaking the core schema.
