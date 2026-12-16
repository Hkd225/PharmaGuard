# React Page Acceptance Matrix

Date: 2026-12-08 · Routes come from `frontend-web/src/app/router.tsx` (not the historical Streamlit count).

Navigation (8 routes):

| Page | Route | Data API | Main actions | Permissions | Browser test | Status |
|---|---|---|---|---|---|---|
| Ringkasan | `/` | meta, investigations, pending, documents | quick navigation, open case | read | Playwright + AppTest | PASS |
| Investigasi (list) | `/investigations` | investigations | search/filter/sort, open | read | Playwright | PASS |
| Wizard | `/investigations/new` | documents, create | 5 steps, validate, create | create_investigation | Playwright (5 steps) | PASS |
| Workspace | `/investigations/:id` | artifacts, evidence, conflicts, audit, shadows, documents | pipeline, decisions | per action | Playwright (tabs + workflow) | PASS (some tabs PARTIAL) |
| Dokumen | `/documents` | documents, upload, detail, approve | upload, filter, detail, SOP approval | upload / approve version | Playwright (load), manual upload | PARTIAL |
| Demo Center | `/demo` | documents, investigations, stages | run 4 scenarios | create/run | Playwright (all 4 gates) | PASS |
| Quality Review | `/review` | investigations, pending, artifacts, conflicts | submit, approve, reject, close | human-only | Playwright + workflow test | PASS |
| Audit | `/audit` | investigations, audit | select case, inspect chain | view_audit_log | Playwright (load) | PARTIAL |
| Help Center | `/help` | none | search topics | read | Playwright | PASS |
| Pengaturan | `/settings` | meta | inspect environment/identity | read | Playwright (load) | PASS |

Workspace tabs (11): Ringkasan, Kronologi, Bukti, RCA, CAPA, SOP, Laporan, Konflik & Coverage, Retrieval & Shadow, Dokumen, Riwayat.

| Tab | Data source | Browser-asserted |
|---|---|---|
| Ringkasan | artifacts + evidence | yes |
| Kronologi | artifacts.timeline_events | yes |
| Bukti | evidence API | yes |
| RCA | artifacts.hypotheses | yes |
| CAPA | artifacts.capa_recommendations | yes |
| SOP | agent output | yes |
| Laporan | artifacts.reports | yes |
| Konflik & Coverage | conflicts API + gate output | yes |
| Retrieval & Shadow | agent output + shadows API | rendered (not asserted) |
| Dokumen | documents API | rendered (not asserted) |
| Riwayat | agent outputs | yes |

Empty states, error states and API-disconnected state are covered by `tests/regression/test_dashboard_apptest.py` and the page-level guards.
Loading states use React Query defaults; long pipeline runs show the stage name (no fabricated percentage).
Permissions: the UI hides/disables unauthorized actions, but the backend is authoritative (verified 403 tests).

Screenshots: `frontend-web/artifacts/page-*.png` (captured by `e2e/screenshots.spec.ts`).
Human visual review has only been done for a subset; the rest are captured, not human-inspected.
