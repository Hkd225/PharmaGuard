# PHARMAGUARD AI - FINAL USER ACCEPTANCE & RELEASE CLOSURE

Date: 2026-12-08 · Repository: `D:\pharmaguard-ai`
Runtime: FastAPI `127.0.0.1:8000` + React SPA `/app` · Python 3.14.0 · Node 24.11.1
Demo DB: `%LOCALAPPDATA%\PharmaGuardAI\demo\data` · Pilot DB: `%LOCALAPPDATA%\PharmaGuardAI\pilot\data`
Production DB: `D:\pharmaguard-ai\data\pharmaguard.db` (not touched; mtime 2026-11-24)

## 1. PREVIOUS PYTHON BASELINE
307 passed before this phase; **verified current result: 307 passed / 0 failed / 0 skipped** (640.31s, exit 0).

## 2. ESLINT
- Dependency findings: `typescript-eslint` (latest 8.75.0) declares peer `typescript >=4.8.4 <6.1.0`; the project had TypeScript 7.0.2, which the tool refuses at runtime.
- Resolution (Approach A, least disruptive): TypeScript **6.0.3** for the dev toolchain (project code unchanged, `tsc --noEmit` still 0 errors); ESLint + `@eslint/js` + `typescript-eslint` + react-hooks/react-refresh installed **without** `--force`/`--legacy-peer-deps`.
- Lint result: **0 errors, 15 warnings** (all `react-refresh/only-export-components`, a dev HMR ergonomics rule; classified non-blocking).

## 3. PILOT BROWSER LOGIN
- Valid login: **PASS** (Playwright against a real pilot server).
- Invalid login: **PASS** - wrong password and unknown user show the same generic message.
- Logout: **PASS** - session cleared, protected route shows the login gate again.
- Session expiration: **NOT MEASURED** (TTL 1h not waited out; invalid/expired token covered by API tests).
- Identity: server authoritative (`/auth/me`).
- Role: from the `local_users` DB record embedded in the signed token.
- Authorization: backend enforces RBAC/ownership; frontend is not the boundary.

## 4. INVESTIGATION WIZARD
Step 1 informasi - PASS; Step 2 dokumen - PASS; Step 3 pemeriksaan dokumen - PASS; Step 4 review - PASS; Step 5 buat - PASS.
Validation: Zod + inline errors, duplicate warning, double-submit guard.
Persistence: investigation is created by the real backend with a server-generated ID.
Resume: **NOT IMPLEMENTED** - the backend has no investigation draft; the UI does not claim restart-surviving drafts.

## 5. REACT PAGE ACCEPTANCE
Routes inspected (from `router.tsx`): `/`, `/investigations`, `/investigations/new`, `/investigations/:id`, `/documents`, `/demo`, `/review`, `/audit`, `/help`, `/settings`, `*`.
Workspace tabs: Ringkasan, Kronologi, Bukti, RCA, CAPA, SOP, Laporan, Konflik & Coverage, Retrieval & Shadow, Dokumen, Riwayat.

- Fully functional: dashboard, investigation list, wizard, demo center, review, help, settings, workspace tabs, audit (permission-aware).
- Partially functional: document upload via the browser file picker (API path proven; file picker not automated), audit interaction with a selected investigation (page load verified).
- Unavailable (no fake buttons): report PDF/DOCX export (Markdown export provided), OIDC login.
- Broken actions: none known.
- Screenshots: `frontend-web/artifacts/page-*.png` (17 pages/views captured).

## 6. PILOT PERSISTENCE
Validation DB: `%LOCALAPPDATA%\Temp\opencode\pharmaguard_pilot_restart_*\pharmaguard.db` (dedicated, not the user's pilot DB).
- Investigation ID: `INV-E6677CC16329`
- Documents: `DOC-D7F740FB109E`, `DOC-22E31C885426`
- Evidence: `EV-294C7796297D`, `EV-E2597BBB9C11`
- Timeline: 1 event · RCA: 2 hypotheses · CAPA: 6 · Report: `RPT-9E8964EBF3E8`
- Shutdown: clean, integrity `ok`, FK violations 0.
- Restart 1: identical counts, evidence resolvable, documents match.
- Restart 2: identical counts.
- `accepted: true` (`pharmaguard_pilot_validation/pilot_restart_results.json`).

## 7. DEMO CENTER
DEMO-01 `SUFFICIENT_EVIDENCE` - PASS · DEMO-02 `INSUFFICIENT_EVIDENCE` - PASS · DEMO-03 `NO_DEVIATION_DETECTED` - PASS · DEMO-04 `INSUFFICIENT_EVIDENCE` (conflict preserved) - PASS. All verified in the real browser against the real API.

## 8. GOVERNANCE
- AI approval: **403**, no mutation.
- Unauthorized human: denied by RBAC/ownership.
- Authorized human (`qa_approver`): approve 200, close 200.
- Approval state: controls only enabled in `human_review` (approve/reject) and `approved` (close).
- Audit: hash chain verified; one transition event per committed transition.
- Concurrency: atomic conditional update (`UPDATE ... WHERE status = from_state`); full race permutations **PARTIAL**.

## 9. FRONTEND QUALITY
- ESLint: PASS (0 errors, 15 warnings).
- Typecheck: PASS (0 errors).
- Vitest: **5 passed**.
- Build: PASS.
- Playwright: **11 passed** in the demo run + **4 passed** in the pilot run.
- Accessibility: axe-core **0 critical/serious** on 5 main pages; full WCAG audit **NOT PERFORMED**.

## 10. PYTHON REGRESSION
Collected: all tests under `tests/`. Passed: **307**. Failed: **0**. Skipped: **0**. Duration: **640.31s**. Exit code: **0**.

## 11. DATABASE ISOLATION
- Demo path: `%LOCALAPPDATA%\PharmaGuardAI\demo\data\pharmaguard.db`
- Pilot path: `%LOCALAPPDATA%\PharmaGuardAI\pilot\data\pharmaguard.db`
- Production path: `D:\pharmaguard-ai\data\pharmaguard.db` - **no writes** (mtime unchanged since 2026-11-24).
- Integrity: `ok` on temp DBs; foreign keys enabled and clean.

## 12. USER ACCEPTANCE
Checklist: `docs/final_user_acceptance_checklist.md` and the React-oriented manual checks in `docs/react_page_acceptance_matrix.md`.
Human testing: **NOT PERFORMED**. Status: `USABILITY PROTOCOL READY - EVALUATION NOT PERFORMED`.

## 13. DEFECT INVENTORY
Critical 0 · High 0 · Medium 8 (7 resolved, 1 documented DEF-05) · Low 7 (all resolved) · Unresolved 1 (DEF-05, documented) · Unreproduced 0.

## 14. DOCUMENTATION
Updated: QUICKSTART, PRODUCT_MANUAL, USER_GUIDE, DEMO_WALKTHROUGH, TROUBLESHOOTING, RELEASE_CHECKLIST, pilot_authentication, ui_architecture, PHARMAGUARD_REACT_FRONTEND_MIGRATION_REPORT, react_page_acceptance_matrix, final_defect_inventory, final_validation_report.
Screenshots: `frontend-web/artifacts/` (React only, no Streamlit).
Instructions verified: launcher, stop, reset, tests, browser URL.

## 15. RESIDUAL RISK R01-R12
- R01 OIDC: NOT IMPLEMENTED (local accounts implemented instead) - external IdP required for full closure.
- R02 External checkpoint: NOT IMPLEMENTED - external trust boundary required.
- R03 Approval: MITIGATED - full concurrent permutations partial.
- R04 Performance: PARTIALLY MITIGATED - P50/P95/P99 measured for retrieval; full stage load partial.
- R05 LLM grounding: PARTIALLY MITIGATED - recall/false-quarantine not measured on live model.
- R06 Backup: MITIGATED - interrupted restore not simulated.
- R07 Semantic scale: PARTIALLY MITIGATED.
- R08 S7: MITIGATED - consistent in current runs; historical case preserved.
- R09 Human usability: NOT PERFORMED.
- R10 Independent validation: NOT PERFORMED.
- R11 Admin DB rewrite: ACCEPTED LIMITATION.
- R12 Dependencies: CLOSED.

## FINAL VERDICT
**COMPLETE FOR CONTROLLED LOCAL PILOT** - for the verified local, synthetic/controlled scope. It is **not** production-ready, **not** GMP-compliant, **not** regulatory-validated, and **not** independently validated. OIDC, external signed checkpoint, human usability and independent validation remain outstanding and must not be claimed as done.
