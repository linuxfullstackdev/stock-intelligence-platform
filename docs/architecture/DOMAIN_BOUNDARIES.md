# Modular Monolith Domain Boundaries (`SIP-17` / `B1`)

This document codifies the runtime package boundaries implementing [ADR-002](../adr/ADR-002-modular-monolith-and-application-stack.md) and `REQ-082`/`REQ-083`.

---

## 1. Layering & Dependency Direction

Allowed import direction flows strictly inward/downward:

```text
api/app.py (HTTP transport)
  └──▶ domains/<domain>/router.py
         └──▶ domains/<domain>/service.py
                ├──▶ domains/<domain>/adapters/   (edge only: market_data, ai_research)
                ├──▶ domains/<other>/contracts.py (public DTOs / Protocols ONLY)
                ├──▶ shared_finance/              (Decimal, IST, FreshnessTier, provenance)
                └──▶ core/                        (Settings, exceptions, DataLayer, registry)
```

### Enforced Rules (Verified Automatically by `test_domain_boundaries.py`)
1. **No cross-domain internal coupling:** Domain `A` may import `sip_platform.domains.B.contracts` (or `B`'s `__init__.py` re-exports of contracts), but must **never** import `B.service`, `B.router`, or `B.adapters`.
2. **Edge adapter containment:** Only `market_data` and `ai_research` may contain `adapters/` packages, and no other domain or `api/` module may import `adapters` directly.
3. **5-layer data separation:** `MASTER_REFERENCE`, `RAW_OBSERVATION`, `NORMALIZED`, `DERIVED`, and `USER_OWNED` models/records stay explicitly separated (`REQ-082`).
4. **Decimal & provenance purity:** `shared_finance` rejects Python `float` inputs, rejects naive datetimes (`Asia/Kolkata` `IST` display / `UTC` storage), preserves `None` with `MissingReason` codes (`None` is never `0`), and raises `MixedFreshnessTierError` if `EOD`, `DELAYED_15M`, `LIVE`, or `SYNTHETIC` observations are combined silently.

---

## 2. Canonical 12-Domain Registry

| Domain Key | Module | Target Phase | Data Layers | Edge Adapters |
|---|---|---:|---|---|
| `accounts_ops` | Accounts & Operations | 1 (`B4`), 10 (`M1`) | `USER_OWNED`, `MASTER_REFERENCE` | No |
| `instruments` | Instrument Master | 2 (`C1`) | `MASTER_REFERENCE` | No |
| `market_data` | Market Data & Corporate Actions | 2 (`C2`–`C5`) | `RAW_OBSERVATION`, `NORMALIZED` | Yes (`ProviderAdapter`) |
| `fundamentals` | Fundamental Research | 2 (`D1`–`D3`) | `RAW_OBSERVATION`, `NORMALIZED`, `DERIVED` | No |
| `screener` | Stock Screener | 3 (`E1`–`E5`) | `DERIVED`, `USER_OWNED` | No |
| `technicals` | Technical Analysis | 4 (`F2`–`F4`) | `DERIVED`, `USER_OWNED` | No |
| `mutual_funds` | Mutual Fund Screener | 5 (`G1`–`G3`) | `MASTER_REFERENCE`, `RAW_OBSERVATION`, `DERIVED` | No |
| `portfolio` | Portfolio | 6 (`H1`–`H3`) | `USER_OWNED`, `DERIVED` | No |
| `trading_lab` | Trading Lab | 7 (`I1`–`I4`) | `USER_OWNED`, `DERIVED` | No |
| `ai_research` | AI Research | 8 (`J1`–`J4`) | `RAW_OBSERVATION`, `DERIVED`, `USER_OWNED` | Yes (`AIProviderAdapter`) |
| `academy` | Academy (LMS) | 9 (`K1`–`K4`) | `MASTER_REFERENCE`, `USER_OWNED` | No |
| `journal` | Trade Journal | 9 (`L1`–`L2`) | `USER_OWNED`, `DERIVED` | No |

The TypeScript workspace under `frontend/src/domains/` mirrors the exact same 12 domain keys so UI routes, state machines (`loading`, `empty`, `partial`, `stale`, `error`), and API types stay aligned with the backend modular monolith.
