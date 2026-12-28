# E6 Frontend stack (`SIP-64`)

Jira: https://linuxfullstackdev.atlassian.net/browse/SIP-64
Decision: ADR-002 (Tailwind CSS, shadcn/ui, TanStack Router, `openapi-typescript`).

## Goal
A working app shell with real routes, and API types generated from the backend instead of written by
hand. No screen shows data yet, and there is no sign-in screen in this task.

## Already done by the lead. Do not change these
- `frontend/package.json` dependencies and `frontend/package-lock.json` (all packages are installed)
- `scripts/export_openapi.py` and `frontend/openapi.json` (the backend's API description)
- `frontend/src/app/router.test.tsx` and `frontend/src/shared/api/types.test.ts` (the tests)
- `.github/workflows/ci.yml`, `frontend/Dockerfile`, all of `backend/`, all of `docs/`

## Files for Gemini to create or change
Only these, all inside `frontend/`:

1. `vite.config.ts`: add the `@tailwindcss/vite` plugin and the alias `@` for `src`. Keep the port and
   proxy. Import `defineConfig` from `vitest/config`.
2. `src/index.css`: `@import "tailwindcss";`, then shadcn/ui colour tokens as CSS variables with an
   `@theme inline` block. Light theme, plus dark through `prefers-color-scheme`. Text contrast must be
   at least 4.5:1. Add one global `:focus-visible` outline that is clearly visible in both themes.
3. `components.json`: shadcn/ui settings (style `new-york`, `rsc` false, `tsx` true, empty Tailwind
   config path, css `src/index.css`, aliases under `@/`).
4. `src/lib/utils.ts`: the shadcn `cn` helper.
5. `src/components/ui/button.tsx` and `src/components/ui/card.tsx`: standard shadcn components.
6. `src/app/AppShell.tsx`: the layout around every page:
   - First, a "Skip to content" link to `#content`, hidden until focused.
   - A header with the platform name linking to `/`, and the text "Research and decision support only".
   - `<nav aria-label="Primary modules">` and `<nav aria-label="Supporting capabilities">`, built from
     `DOMAIN_MODULE_LIST`, using TanStack Router `Link`. The current page's link gets
     `aria-current="page"` and a cue other than colour (for example an underline or bold text).
   - `<main id="content" tabIndex={-1}>` holding the `Outlet`.
   - Usable at 360 px wide: no hidden navigation and no sideways scrolling of the page.
7. `src/app/HomePage.tsx`: `<h1>Stock Intelligence Platform</h1>`, a short introduction, and one card
   per primary module that links to it.
8. `src/app/ModulePlaceholder.tsx`: takes a `DomainModuleDescriptor`; shows its name as `<h1>` and
   "This module is not built yet. It is planned for phase N."
9. `src/app/NotFoundPage.tsx`: `<h1>Page not found</h1>` and a link to `/`.
10. `src/app/router.tsx`: code-based routes, no file-based route generation. Export
    `createAppRouter(history?: RouterHistory)`. One route for `/` and one per entry of
    `DOMAIN_MODULE_LIST`, built in a loop from `routePath`. Use `NotFoundPage` as the root route's
    `notFoundComponent`. Register the router type with TanStack Router's `Register` interface.
11. `src/App.tsx`: only a `QueryClientProvider` around `RouterProvider`. `src/main.tsx`: import
    `./index.css`.
12. `package.json` scripts only: add
    `"generate:api": "openapi-typescript openapi.json -o src/shared/api/schema.d.ts"`.
13. `src/shared/api/types.ts`: `export type ApiSchema<K extends keyof components["schemas"]> =
    components["schemas"][K];`, importing from `./schema`. The lead generates `schema.d.ts`.
14. `src/domains/accounts_ops/contracts.ts`: replace every handwritten type with an alias of the
    generated one, keeping the exported names: `UserRole`, `UserProfile` = `UserProfileResponse`,
    `TokenPair` = `TokenPairResponse`, `AuthSession` = `AuthSessionResponse`, `RegisterInput` =
    `RegisterRequest`, `LoginInput` = `LoginRequest`, `ProfileUpdateInput` = `ProfileUpdateRequest`.
    Keep `hasRole` unchanged.

## Rules
- TypeScript strict. No `any`, no `@ts-ignore`, no type assertions to silence errors.
- No new packages. Do not run commands.
- No invented prices, companies or figures anywhere, not even as examples.
- Domain folders must not import from `src/app`.
- Do not edit the tests to make them pass.

## Keeping the types in step
After a backend API change, update and commit both files:
```bash
cd backend && python ../scripts/export_openapi.py
cd ../frontend && npm run generate:api
```
CI's backend job fails if `openapi.json` differs from the backend. CI's frontend job regenerates
`schema.d.ts` and fails if it differs from the committed file.

## Acceptance
- All 12 module paths open their page directly, and unknown paths show "Page not found".
- `npm run typecheck`, `npm test` and `npm run build` pass, and both CI checks above work.
- The lead checks the shell with a keyboard and at 360 px in a real browser.

## Out of scope
Sign-in and session handling, API calls, charts, tables, a theme switch, and any module's real page.
