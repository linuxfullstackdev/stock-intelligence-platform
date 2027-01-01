# ADR-004: Data Licensing, Financial Conventions, AI Policy, Alerts & Compliance

- **Status:** Approved by product owner (confirmed 2026-12-27; drafted 2026-12-03 under SIP-15, PR #53)
- **Date:** 2026-12-03
- **Addresses:** [OPEN_DECISIONS.md](../requirements/OPEN_DECISIONS.md) `#2`, `#3`, `#6`, `#9`, `#10`, `#13`, `#14`; [REQUIREMENTS_MATRIX.md](../planning/REQUIREMENTS_MATRIX.md) `REQ-026`, `REQ-037`, `REQ-046`, `REQ-049`, `REQ-057`, `REQ-062`, `REQ-063`, `REQ-071`, `REQ-089`, `REQ-094`, `REQ-099`, `REQ-102`, `REQ-105`
- **Gates Tasks:** `C2`–`C5`, `D1`–`D3`, `E5`, `F2`, `G1`–`G3`, `H1`–`H3`, `J1`–`J4`, `K1`–`K4`, `M3`, `M4`

---

## 1. Context

Across Phases 2–10, domain modules require unambiguous rules for legal data sourcing, Indian market financial math, portfolio accounting, mutual-fund benchmarking, AI governance, LMS media hosting, screen alerts, and regulatory compliance so agents never silently invent financial logic or violate vendor terms.

---

## 2. Decision

### 2.1 Market, Fundamental & Mutual-Fund Data Sourcing (`OPEN_DECISIONS` #2, #3, `REQ-057`)
- Build strictly behind pluggable **`ProviderAdapter`** interfaces (`C2`) registered in a mandatory **`source_registry`** table storing `provider_id`, `licence_type`, `permitted_use` (`PERSONAL_ONLY` / `COMMERCIAL`), `fields_allowed`, `retention_ttl_days`, `attribution_text`, `rate_limit_rpm`, and `freshness_tier` (`EOD`, `DELAYED_15M`, `SYNTHETIC`).
- **Initial Sourcing Direction:** Combine **official public datasets** (official NSE EOD/corporate disclosures & AMFI daily Mutual Fund NAV files where permitted) with **personal broker / licensed vendor APIs strictly within their written API terms** (no scraping, no credential sharing, no unauthorized redistribution).
- **Dev & CI Safeguard:** Use deterministic, explicitly labeled **`SYNTHETIC` test fixtures** in dev/CI until owner-supplied vendor API credentials and checked `source_registry` T&Cs are enabled per environment (`C2`).

### 2.2 Financial, Corporate-Action, Portfolio & MF Conventions (`OPEN_DECISIONS` #6, #9, `REQ-026`, `REQ-062`, `REQ-063`, `REQ-089`, `REQ-102`)
- **Arithmetic & Nulls:** Use exact `Decimal` arithmetic (`ROUND_HALF_UP` explicitly defined per ratio scale; missing inputs remain `NULL` and fail filter comparisons rather than coercing to `0`).
- **Financial Statements (`D1`–`D3`):** Default to **Consolidated** statements where reported, with automatic labeled fallback to **Standalone** when consolidated is absent, plus an explicit UI/API toggle; **never silently mix Consolidated and Standalone numbers** inside peer comparisons (`REQ-086`). Compute **`TTM`** from the trailing **4 reported quarters** with restatement version lineage preserved.
- **Price Adjustments (`C4`, `F2`, `I2`):** Default charts, technical indicators, and screeners to **split + bonus adjusted prices**; retain **raw unadjusted prices** alongside an optional **dividend-adjusted Total Return** series for long-horizon backtesting/returns (`REQ-062`). Prevent unadjusted discontinuities across corporate actions (`REQ-028`).
  - **Exception approved by the owner on 2027-01-01:** Upstox offers no unadjusted prices, so none are kept or shown while it is the price source. Its values are stored as received. The exact method is in [corporate-actions.md](../tasks/corporate-actions.md).
- **Portfolio Accounting (`H1`–`H2`):** Use **`FIFO` (First-In, First-Out)** lot matching for realized P&L and Indian short-term/long-term holding period tracking (also displaying intuitive average holding cost as a secondary reference metric). MVP imports support **manual entry + standardized CSV/broker/RTA CSV templates** (e.g., equity tradebook & CAMS/KFintech styles); defer live broker OAuth sync pending separate security/token review.
- **Mutual Funds (`G1`–`G3`):** Keep `(scheme, Direct/Regular plan, Growth/IDCW option)` strictly separate; benchmark against **Total Return Index (`TRI`)** as mandatory standard (explicitly flagging any `PRI` fallback if `TRI` is absent) and align non-business/holiday dates to the **prior available NAV observation** (`REQ-089`).
- **Number & Time Formatting (`REQ-102`):** Display money in **INR (`₹`)** using Indian digit grouping and **`Lakhs (L)` / `Crores (Cr)`** formatting in tables/cards, showing exact `Decimal` precision on hover and **raw numeric decimals** in CSV/JSON exports; display all timestamps in **`IST (Asia/Kolkata)`** alongside UTC audit timestamps in storage.

### 2.3 AI Research, Academy Media, Alerts & Compliance (`OPEN_DECISIONS` #10, #13, #14, `REQ-067`, `REQ-071`, `REQ-094`, `REQ-099`, `REQ-105`)
- **AI Research (`J1`–`J4`):** Pluggable provider abstraction supporting **owner/BYOK encrypted API keys** (`OpenAI`, `Anthropic`, `Gemini`) plus optional local **`Ollama`**; enforce hard per-user/daily token and spend caps; exclude private Portfolio and Trade Journal context **by default** unless the account-wide setting (`ai_private_data_opt_in`, off by default) is on **and** the user grants explicit per-request opt-in (`REQ-045`). Deterministic domain code computes every number; LLMs explain results with citation provenance and must pass prompt-injection & zero-ungrounded-numeric-claim eval gates (`J4`, numeric thresholds locked in `J1`/`J4` spec).
- **Academy / LMS (`OPEN_DECISIONS` #13, `K1`–`K4`):** Host original/authored Markdown lessons, diagrams, interactive quizzes, and downloadable resources locally; embed videos externally (`YouTube unlisted`, `Vimeo`, or external stream links) rather than running VPS video transcoding (`$20–$40/mo` VPS constraint).
- **Screen Alerts (`E5`, `REQ-099`):** Support **in-app alert feed + Email (`SMTP`) + optional Telegram/Webhook** delivery with explicit user opt-in, per-screen cooldown throttling, and configurable quiet hours (`IST`).
- **Accessibility & Legal Gates (`OPEN_DECISIONS` #14, `REQ-067`, `REQ-071`):** Target **`WCAG 2.1 Level AA`** desktop-first responsive UX with mobile snapshot support (`>= 375 px` viewport). Implement non-advisory SEBI disclaimers, source attribution, consent logs, and full user data export/deletion across Phases 1–10; require **formal Indian SEBI / DPDP / vendor-licensing legal sign-off (`M4`)** as a hard release gate before any multi-user or public launch.

---

## 3. Consequences, Costs & Risks

- **Personal Broker API T&Cs:** Personal broker APIs generally forbid redistribution or multi-user caching. Enforcement via `source_registry.permitted_use = PERSONAL_ONLY` ensures personal-first deployment stays compliant and cleanly blocks any future SaaS multi-user exposure until commercial vendor licenses replace personal feeds (`C2`).
- **Reversibility:** High for AI providers, alert channels, and CSV templates; low-to-medium if changing fundamental `D2` or `FIFO` accounting conventions once user/derived history exists (hence locking these definitions before Phase 2/6 coding).
