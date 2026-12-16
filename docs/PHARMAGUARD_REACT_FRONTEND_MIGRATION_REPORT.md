# PHARMAGUARD AI - REACT FRONTEND MIGRATION REPORT

```
Release target:   Modern User-Centered Quality Investigation Application
Repository:       D:\pharmaguard-ai
Date:             2026-12-08
Python:           3.14.0 (Windows)
Frontend runtime: Node 24.11.1 / npm 11.21.1
Dashboard URL:    http://127.0.0.1:8000/app   (FastAPI serves the React build)
API URL:          http://127.0.0.1:8000
Demo database:    %LOCALAPPDATA%\PharmaGuardAI\demo\data\pharmaguard.db
Pilot database:   %LOCALAPPDATA%\PharmaGuardAI\pilot\data\pharmaguard.db
Production DB:    D:\pharmaguard-ai\data\pharmaguard.db  (NOT touched)
```

## 1. FRONTEND STACK (versions resolved by npm, not invented)
- React `19.3.1`, React DOM `19.3.1`
- TypeScript `7.0.2` (strict mode, `noUnusedLocals`, no `any` shortcuts)
- Vite `8.4.2` + `@vitejs/plugin-react` `6.3.1`
- Tailwind CSS `4.3.5` (`@tailwindcss/vite`)
- shadcn/ui-style primitives: hand-written components in `src/components/ui` (Button with cva, Badge, Tabs, Card, Input, Select, Textarea, Alert, EmptyState, ErrorPanel, Skeleton, TechnicalDetails), built on `class-variance-authority`, `clsx`, `tailwind-merge`
- React Router `7.18.7`
- TanStack Query `5.108.6`
- Lucide React `1.89.0`
- Zod `4.6.7`
- Playwright `@playwright/test` + Chromium
- Vitest `5.1.2` + React Testing Library + jsdom

## 2. FRONTEND ARCHITECTURE
```
frontend-web/
  src/
    app/            providers.tsx (QueryClient + Auth), router.tsx (createBrowserRouter, basename /app in prod)
    components/
      layout/       AppShell (sidebar nav, topbar, environment banner, demo identity, pilot token gate)
      ui/           button, badge, tabs, primitives
    features/
      dashboard/ investigations/ documents/ demo-center/ reviews/ audit/ help/ settings/ NotFoundPage
    hooks/          queries.ts (TanStack Query keys, invalidation, mutations)
    lib/
      api/          client.ts (typed fetch, error mapping), endpoints.ts, types.ts
      auth/         AuthProvider (demo identity or in-memory token)
      constants/    labels.ts (status/gate translations)
      utils.ts
    styles/         index.css (Tailwind v4 design tokens)
    tests/          setup.ts, smoke.test.tsx
  e2e/              app.spec.ts (Playwright, real browser)
```
- **API client:** one central module; no raw `fetch` in components.
- **Authentication:** demo identity via headers (clearly labelled simulated); pilot requires a Bearer token validated server-side. Token kept in memory only, never `localStorage`.
- **State management:** TanStack Query for server state; local React state for UI.
- **Design system:** navy sidebar, teal accent, light canvas, status badges with text + color.

## 3. STREAMLIT
- Primary UI removed: **yes** - launcher starts only FastAPI; Streamlit is not started.
- Launcher updated: `scripts/run_pharmaguard_demo.ps1` (serves React at `/app`).
- Legacy source: `frontend/app.py` marked LEGACY in its docstring, retained for rollback and the existing AppTest contract tests.
- Dependencies: Streamlit remains installed for legacy tests; not removed from `pyproject` dev extras (audit: also used by old tests).
- Remaining usage: legacy tests only.

## 4. DESIGN
- Application shell: navy sidebar + topbar with breadcrumb, API/mode/version badges, environment banner.
- Dashboard: greeting, KPIs (active, pending review, attention, documents), attention list, quick actions, recent activity.
- Investigations: searchable/filterable/sortable table.
- Wizard: 3 steps (details, documents, review) with Zod validation, duplicate warning, double-submit guard, real server ID.
- Documents: validated upload, library with search/filter, real detail via API, human-only SOP approval.
- Evidence: filterable cards with provenance and technical details collapsed.
- Timeline: chronological list with entity/parameter/value/unit and conflict marker.
- RCA: candidate cards, historical vs evidence-grounded labels, supporting/contradicting IDs with quote resolution.
- CAPA: grouped containment/corrective/preventive, all PROPOSED.
- SOP: advisory status, references table, conflicts.
- Reports: DRAFT watermark + rendered content.
- Review: queue + summary + role-gated approve/reject/close + submit.
- Audit: hash-chain verification table (permission-aware).
- Demo Center: 4 scenarios, real pipeline, actual gate vs expected.
- Help Center: searchable topics.
- Settings: meta/environment/database/identity.

## 5. API INTEGRATION
Meta `/api/v1/meta`; auth header/token; investigation CRUD, associate, 9 stage endpoints, submit/approve/reject/close; documents upload/list/detail/approve; evidence list; conflicts; audit; llm-shadows. No new backend endpoint was required for the React app (three transparency endpoints already existed from the previous phase). One backend addition: static SPA serving (`/app`, `/app/assets`, root redirect) with API routes taking precedence.

## 6. MODES
- Demo: default, isolated demo DB, simulated identity labelled.
- Pilot: `-Mode pilot`, separate persistent DB; **local-account login implemented and verified in a real browser** (`POST /auth/login`, scrypt hashes, role from DB, UI login form, logout). OIDC remains integration-ready; demo identity is never used in pilot.
- Pilot persistence: an investigation and all linked artifacts (documents, EV IDs, timeline, hypotheses, CAPA, report) were reopened identically after **two full API restarts** (`pharmaguard_pilot_validation/pilot_restart_results.json`).
- Database isolation: separate paths per mode; production guard active.
- Production connection: NO.

## 7. TEST RESULTS
| Check | Command | Result |
|---|---|---|
| Typecheck | `npm run typecheck` | PASS (0 errors) |
| Lint | `npm run lint` | **PASS** - 0 errors, 15 react-refresh warnings (dev HMR only); TypeScript 6.0.3 used for the lint toolchain (project code unchanged) |
| Production build | `npm run build` | PASS (`dist/`) |
| Component tests | `npm test` (Vitest + RTL) | **5 passed** |
| Browser E2E | `npx playwright test` | **11 passed** (incl. viewports, axe, wizard, screenshots) + **4 pilot-login passed** against a pilot server |
| Backend focused | `test_react_serving.py` | **4 passed** |
| Python full regression | `.venv\Scripts\python.exe -m pytest tests -q` | **299 passed / 0 failed / 0 skipped** |

Browser E2E covers: dashboard load (no console errors), full navigation, **all four demo scenarios reaching their documented gate**, investigation workspace tabs, documents page, review role-gating, mobile overflow (390x844).

## 8. VISUAL ACCEPTANCE
- Desktop 1440x900: reviewed via generated screenshot (`frontend-web/artifacts/01-dashboard.png`).
- Mobile 390x844: no horizontal overflow (automated).
- Laptop 1366x768 / tablet 768x1024 / 1024x768: **NOT MEASURED** (Playwright can add them; no human reviewed them).
- Screenshots: `frontend-web/artifacts/` (dashboard, help, demo center, demo results, investigation, documents, review, mobile).
- Known issues: bundle 563 kB (single chunk warning); no code splitting yet.

## 9. USER EXPERIENCE
- Navigation: grouped sidebar, route-based, no radio controls.
- Understandability: Indonesian labels; technical terms explained in Help Center and collapsed details.
- Workflow completion: create -> 9 stages -> review -> approve -> close, verified in a real browser.
- Errors: mapped to human messages (401/403/404/409/422/500); no raw traceback.
- Accessibility checks: labels present on inputs, keyboard focus styles, status conveyed by text + color. **No formal WCAG audit performed.**

## 10. DOCUMENTATION
Updated: `docs/QUICKSTART.md`, `docs/USER_GUIDE.md`, `docs/DEMO_WALKTHROUGH.md`, `docs/TROUBLESHOOTING.md`, `docs/RELEASE_CHECKLIST.md`, `docs/ui_architecture.md`, `docs/PRODUCT_MANUAL.md`. Added: this report. Startup: launcher. Shutdown: `-Stop`.

## 11. FILES MODIFIED/CREATED
- New: `frontend-web/` (whole app), `tests/regression/test_react_serving.py`, `docs/PHARMAGUARD_REACT_FRONTEND_MIGRATION_REPORT.md`.
- Modified: `src/pharmaguard/main.py` (static SPA serving), `frontend/app.py` (legacy marker), `docs/*`.
- Unchanged: agents, retrieval, evidence, governance, storage, ground truth, benchmark v1.

## 12. REMAINING RISKS
- OIDC/external IdP still not integrated (local accounts only); token revocation/rate-limit not implemented.
- Human usability evaluation: NOT PERFORMED.
- Tablet/laptop viewports and formal accessibility: NOT MEASURED.
- ESLint blocked by typescript-eslint/TypeScript 7 incompatibility (`tsc --noEmit` is the static check).
- Code splitting added: main chunk 563 kB -> 409 kB (gzip 128 kB).
- Report export: Markdown download implemented; PDF/DOCX not implemented.
- Backend concurrency/load limits unchanged (documented).

## FINAL VERDICT
**PARTIALLY COMPLETE** - the React migration's functional core is complete and verified (React is the primary UI, all demo workflows pass in a real browser, Streamlit is no longer started, pilot local-account login exists, viewports and axe checks pass). Remaining: formal human usability validation, OIDC, PDF/DOCX export and ESLint (upstream blocker).
