# Stock Intelligence Platform — Frontend Guide (`React + Vite + TypeScript`)

This frontend implements the **TypeScript SPA** baseline from [ADR-002](../docs/adr/ADR-002-modular-monolith-and-application-stack.md) and mirrors the 12 modular monolith backend domains (`SIP-17` / `B1`).

> **How Node works here:** Node.js + `npm` are used **only on your development laptop and in GitHub CI (`B3`)** to check TypeScript types, run unit tests, and compile `src/` into static files (`dist/`). In production on your VPS, Nginx/Caddy serves those compiled static files with zero Node runtime memory overhead.

---

## Day-to-Day Commands (Run Inside `frontend/`)

When you are connected to the internet and ready to install dependencies (typically alongside `B2` local setup):

```bash
cd frontend

# 1. Install the exact versions in package-lock.json (creates node_modules/ — never commit node_modules/)
npm ci

# 2. Check TypeScript types strictly without building
npm run typecheck

# 3. Start local hot-reloading UI dev server (http://localhost:5173)
npm run dev

# 4. Run frontend unit tests (Vitest)
npm test

# 5. Produce production static files inside frontend/dist/
npm run build
```

---

## Directory Layout

- `package.json` — Dependencies (`React`, `TanStack Query`, `TanStack Table`, `TradingView Lightweight Charts`, `Recharts`, `Vite`, `TypeScript`) and npm scripts (`dev`, `build`, `typecheck`, `test`).
- `tsconfig.json` — Strict TypeScript compiler configuration (`strict: true`, path alias `@/*`).
- `src/shared/types.ts` — Shared platform types (`FreshnessTier`, `UiLoadState` covering `loading | empty | partial | stale | error`, `DecimalString`, `IstTimestamp`, `StatementBasis`).
- `src/domains/` — 12 isolated domain modules (`accounts_ops` through `journal`) matching `backend/src/sip_platform/domains/` 1:1.
- `src/app/` — App shell, routes (TanStack Router), home, placeholder and not-found pages.
- `src/components/ui/` — shadcn/ui components, styled with Tailwind CSS from `src/index.css`.
- `src/shared/api/` — Types generated from the backend. Never edit `schema.d.ts` by hand: after an API change run `python ../scripts/export_openapi.py` in `backend/`, then `npm run generate:api` here, and commit both files.
