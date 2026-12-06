# Stock Intelligence Platform — Backend Skeleton (`SIP-17` / `B1`)

Python `3.12+` FastAPI modular monolith implementing strict domain boundaries (`ADR-002`), decimal-safe finance primitives (`shared_finance`), `IST (Asia/Kolkata)` timezone utilities, and raw-vs-derived data provenance boundaries (`ADR-004`).

## Quick Local Run (No Database Required Yet for `B1`)

Run from `backend/`:

```bash
# Run full boundary, finance, and API skeleton tests with built-in unittest
PYTHONPATH=src python3 -m unittest discover -s tests -v

# Start local API skeleton (if uvicorn is installed)
PYTHONPATH=src uvicorn sip_platform.api.app:app --reload
```

If `pytest` / `ruff` / `mypy` dev extras are installed:

```bash
pytest
ruff check src tests
mypy src
```

## Directory Overview

- `src/sip_platform/core/` — App settings (env-driven, zero secrets), domain exceptions, and the canonical 5-layer / 12-domain registry.
- `src/sip_platform/shared_finance/` — Strict `Decimal` helpers (rejecting binary `float`), null-safe math (`None` != `0`), `IST` timezone enforcement, and `FreshnessTier` checks.
- `src/sip_platform/domains/` — 12 isolated domain modules, each exposing typed `contracts.py`, `service.py`, and `router.py`, plus edge `adapters/` on `market_data` and `ai_research`.
- `src/sip_platform/api/` — FastAPI application factory (`/health`, `/api/v1/domains`, and domain status endpoints).
- `tests/` — Automated AST boundary checks, finance edge-case fixtures, and API contract tests.
