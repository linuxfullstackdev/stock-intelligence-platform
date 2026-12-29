# C2 Provider adapter and source registry (`SIP-22`)

Jira: https://linuxfullstackdev.atlassian.net/browse/SIP-22
Requirements: `REQ-054`, `REQ-057`. Decision: ADR-004 section 2.1. Builds on C1 (`SIP-21`).

## Goal
Record what each data source allows, let only an admin approve one, and fetch prices only from an
approved source within its limits.

## Owner decision (2026-12-28)
- Upstox is the source for daily and 15-minute prices. NSE end-of-day files are an option.
- Upstox's policy allows private storage and own analysis, not showing data to others.
- NSE's terms could not be read, so its permitted use is `UNCONFIRMED`, it cannot be approved, and
  it has no adapter.

## Fetch rules
- `providers.open_upstox` is the only way to open a connection. It needs an approved source and
  `SIP_UPSTOX_ANALYTICS_TOKEN`, and all feeds of a provider share one rate limiter.
- Approval is read again before every request, so a revocation stops an adapter already in use.
- C2 shows no prices to anyone. From C3 on, every endpoint, export or AI request that returns data
  from a `PERSONAL_ONLY` source, or figures from which it can be rebuilt, must be limited to the
  owner's account and have a test for it.
- The limiter works within one process. C3 must run a single fetching process per provider.

## Not confirmed by Upstox's documents
- Whether prices are adjusted for splits and bonuses. Bars carry the basis `UNCONFIRMED`, and
  nothing may calculate returns from them until C4 settles it. A test on 2026-12-29 found daily
  prices already adjusted across four known events (see `price-ingestion.md`).
- Whether same-day candles are live or delayed. Only completed days (India time) are fetched.
- Use with AI models. `ai_use_allowed` is false for every source.

## Already written by the lead: do not change
- In `domains/market_data/`: `contracts.py`, `errors.py`, `models.py`, `providers.py` and `adapters/`
- `core/config.py`, `core/dependencies.py`, `.env.example`, `backend/migrations/`
- All files in `backend/tests/`

## Gemini implements
Change only these files under `backend/src/sip_platform/`:
1. `domains/market_data/registry.py` (new)
2. `domains/market_data/router.py`
3. `domains/market_data/__init__.py` (export the new public contracts, nothing else)
4. `api/app.py` (wiring only)

### `SourceRegistryService` in `registry.py`
A plain class. Leave `MarketDataService` and its "skeleton" status unchanged. Each method takes a
SQLAlchemy `Session` first and returns `DataSourceContract`. Datetimes are returned in UTC
(SQLite returns naive ones: treat them as UTC).
- `list_sources(session) -> tuple[DataSourceContract, ...]`, ordered by `source_id`
- `get_source(session, source_id)`: unknown raises `NotFoundError`
- `require_approved(session, source_id)`: raises `SourceNotApprovedError` unless `APPROVED`
- `approve(session, source_id, actor_user_id, request: SourceApprovalRequest)`: raise the core
  `ValidationError` if `terms_checked_on` is after today in India (`to_ist`). Set the status, the
  terms date, the user and the current UTC time, then commit. If `permitted_use` is
  `UNCONFIRMED`, raise `ConflictError` saying the permitted use must be recorded first.
- `revoke(session, source_id)`: set `REVOKED`, keep the approval evidence, then commit.
- `approve` and `revoke` lock the row with `with_for_update()`.

### Router
Keep `router` as the public status router. Add two routers with prefix `/market_data/sources` and
tag `Data Sources`, using `DbSessionDep` and `ActorUserIdDep` from `core/dependencies.py`:

| Router | Method and path | `operation_id` |
|---|---|---|
| `sources_router` | `GET ""` | `data_sources_list` |
| `sources_router` | `GET /{source_id}` | `data_sources_get` |
| `sources_admin_router` | `POST /{source_id}/approve` with `SourceApprovalRequest` | `data_sources_approve` |
| `sources_admin_router` | `POST /{source_id}/revoke` | `data_sources_revoke` |

### Wiring in `api/app.py`
- Include `sources_router` with `dependencies=[Depends(get_current_principal)]`.
- Include `sources_admin_router` with a small dependency defined in `app.py` that depends on
  `require_roles(UserRole.ADMIN)` and sets `request.state.actor_user_id = principal.user_id`.
- `market_data` must not import `accounts_ops` internals.
- Map `SourceNotApprovedError` to HTTP 409. Do not map `ProviderError`: no endpoint fetches yet.

## Acceptance
From `backend/`: `pytest`, `ruff check src tests`, `ruff format --check src tests` and `mypy src`
pass. Do not edit tests, call Upstox, or create a virtual environment or lock file. Never print or
load full datasets.

## Out of scope
Storing prices and scheduled jobs (C3), index and BSE prices, the Upstox security list, adjusting
prices (C4), delisted securities (Upstox's list leaves them out), and any screen.
