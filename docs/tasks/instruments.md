# C1 Instrument master (`SIP-21`)

Jira: https://linuxfullstackdev.atlassian.net/browse/SIP-21
Requirements: `REQ-020`, `REQ-059`, `REQ-061`. Decision: ADR-001 item 2.

## Goal
Give every security one internal ID that never changes, even when its symbol, name or listing
does, and answer "what did this symbol mean on this date?".

## Already written by the lead: do not change
- `domains/instruments/contracts.py`, `isin.py`, `models.py`, `reconciliation.py`
- `core/dependencies.py`: `DbSessionDep`, shared by all routers
- `backend/migrations/versions/20261228_0002_instruments.py`
- All files in `backend/tests/`

### Data rules
- ISIN, name and listing are versioned over `[valid_from, valid_to)`. `valid_to` is exclusive;
  NULL means current.
- Identity comes from the ISIN. Indices have none and use exchange, symbol and series.
  An index row with an ISIN is a conflict.
- Never guess. These are reported as conflicts and not applied: a new ISIN on a symbol that another
  security still holds, a symbol swap, a changed security type, mixed synthetic and real data, a
  stale snapshot, and a delisted row whose symbol is not the security's current one.
- A listing missing from a snapshot is reported, never treated as delisted.
- An exchange may reuse a symbol once its holder is delisted or renamed. A new holder with its own
  ISIN gets a new ID and is not a conflict.
  An index symbol seen again after delisting is a conflict, as no ISIN shows if it is the same index.
- The result never depends on row order. Rows that contradict each other (duplicates, or one ISIN
  with two names or security types) are all reported and none is applied.
- A snapshot older than the newest one applied, on any exchange, is stale: every row is reported
  and none is applied. Each snapshot with at least one accepted row leaves a row
  in `instrument_snapshots`; a fully rejected one does not count as applied.
  Replaying the same snapshot adds no row.
- PostgreSQL also rejects overlapping periods and unknown security types.

## Gemini implements
Change only these files under `backend/src/sip_platform/`:
1. `domains/instruments/service.py`
2. `domains/instruments/router.py`
3. `domains/instruments/__init__.py` (export the new public contracts, nothing else)
4. `api/app.py` (wire the new router only)

### Service: `InstrumentMasterService`
Set `implementation_status = "active"`. Every method takes a SQLAlchemy `Session` first and only
reads. Use SQLAlchemy expressions, never SQL strings. Do not load whole tables into Python.

- `resolve_by_symbol(session, exchange, symbol, *, series=None, as_of=None)
  -> InstrumentContract | None`
  - Trim and upper-case exchange, symbol and series.
  - Without `as_of`, use open rows. With it, use rows where
    `valid_from <= as_of AND (valid_to IS NULL OR valid_to > as_of)`, and take the ISIN and name
    valid on that date too.
  - Ignore `DELISTED` listings. No match returns `None`.
  - If matches belong to more than one `instrument_id`, raise `ConflictError` asking for a series.
  - If one instrument matches in several series, prefer `EQ`, then the lowest series.
- `get_instrument(session, instrument_id) -> InstrumentContract`
  - Current identity. Prefer listings in this order: `ACTIVE`, `SUSPENDED`, `DELISTED`; then
    exchange `NSE` first; then series `EQ` first; then exchange and series ascending.
  - Unknown ID raises `NotFoundError`.
- `get_history(session, instrument_id) -> InstrumentHistory`
  - ISINs, names and listings ordered by `valid_from`, then exchange and series for listings.
  - Read all three version tables in one SQL statement (for example `union_all` with a kind
    column), so a concurrent reconciliation cannot give a mixed result.
  - Unknown ID raises `NotFoundError`. SQLite returns naive datetimes: treat them as UTC, as
    `_as_utc` does in `domains/accounts_ops/service.py` (do not import it from there).
- `search(session, *, query=None, exchange=None, security_type=None, include_delisted=False,
  limit=50, offset=0) -> InstrumentPage`
  - One item per open listing. `query` is a case-insensitive "contains" match on symbol, name or
    ISIN. Escape `%`, `_` and the escape character so they match as text.
  - Order by symbol, exchange, series, then `instrument_id`. `total` counts all matches.
- `is_active` is true only when the status is `ACTIVE`.

### Router
Keep `router` as the public status router. Add `data_router = APIRouter(prefix="/instruments",
tags=["Instrument Master"])` using `DbSessionDep` from `sip_platform.core.dependencies`:

| Method and path | Parameters | Response | `operation_id` |
|---|---|---|---|
| `GET ""` | `q` (max 64), `exchange`, `security_type`, `include_delisted`, `limit` 1-100 (50), `offset` >= 0 | `InstrumentPage` | `instruments_search` |
| `GET /resolve` | `symbol` (1-32), `exchange` (`NSE`), `series`, `as_of` | `InstrumentContract` | `instruments_resolve` |
| `GET /{instrument_id}` | UUID | `InstrumentContract` | `instruments_get` |
| `GET /{instrument_id}/history` | UUID | `InstrumentHistory` | `instruments_history` |

- Declare `/resolve` before `/{instrument_id}`. An unresolved symbol raises `NotFoundError`.
- There are no write endpoints.

### Wiring in `api/app.py`
Include `data_router` after the existing domain routers with
`dependencies=[Depends(get_current_principal)]`, imported from
`sip_platform.domains.accounts_ops.dependencies`. The instruments domain must not import it: that
would break `docs/architecture/DOMAIN_BOUNDARIES.md`. The status endpoint stays public.

## Acceptance
From `backend/`: `pytest`, `ruff check src tests`, `ruff format --check src tests` and `mypy src`
pass. The PostgreSQL tests run when `SIP_TEST_POSTGRES_URL` is set, as in CI, and are skipped
otherwise. Do not edit tests. Use only the synthetic fixtures. Never print or load full datasets.

## Out of scope
Vendor adapters and raw payload storage (C2, C3), ISIN changes from corporate actions (C4),
mutual-fund scheme identity (G1), and any screen.
