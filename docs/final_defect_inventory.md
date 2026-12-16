# Final Defect Inventory

Date: 2026-12-08 · Project: `D:\pharmaguard-ai`
Scope: demo acceptance scope of the synthetic PoC. No claim of being bug-free.

## Severity summary

| Severity | Found | Fixed | Unresolved (documented) |
|---|---:|---:|---:|
| CRITICAL | 0 | 0 | 0 |
| HIGH | 0 | 0 | 0 |
| MEDIUM | 4 | 3 | 1 |
| LOW | 3 | 3 | 0 |
| OBSERVATION | 6 | - | 6 |

## Defects fixed in this sprint

### DEF-01 - Knowledge Graph registration failure was swallowed (LOW -> fixed)
- Area: storage / startup. File: `src/pharmaguard/storage/sqlite.py` (`init_db`).
- Reproduction: break the KG import; startup continued silently without `kg_nodes`/`kg_edges`.
- Expected: failure is visible. Actual (before): `except Exception: pass`.
- Root cause: silent handler. Fix: `logger.warning(..., exc_info=True)`.
- Regression: covered by `tests/regression/test_reliability_atomicity_fk_kg.py` (KG tables exist).
- Remaining risk: low.

### DEF-02 - Foreign-key PRAGMA listener failed silently (LOW -> fixed)
- Area: connection setup. File: `storage/sqlite.py` (`make_engine`).
- Expected: a failed `PRAGMA foreign_keys=ON` is at least logged.
- Actual (before): `except Exception: pass`.
- Fix: `logger.warning`. Migration PRAGMA probes now log at debug instead of silent `return`.
- Regression: `test_foreign_keys_active_on_every_connection`.
- Remaining risk: low.

### DEF-03 - Document list never reported versions (`version_count` always 0) (MEDIUM -> fixed)
- Area: storage/API/UI. File: `storage/sqlite.py` (`list_documents`).
- Reproduction: upload a document; `GET /documents` shows `version_count=0` although a version exists.
- Root cause: `list_documents` called `_document_from_orm(row)` without loading `document_versions`.
- Impact: misleading UI and, combined with `save_document`'s delete-and-reinsert behavior, a round-trip could erase version history.
- Fix: load versions per document before returning the domain object.
- Regression: `tests/regression/test_final_defects.py::test_uc_doc_list_reports_version_count`.
- Remaining risk: N+1 query at PoC scale only.

### DEF-04 - Failed AgentOutput still advanced the workflow (MEDIUM -> fixed)
- Area: orchestration. File: `api/investiguations.py` (`_run_stage`).
- Reproduction: agent returns `status="failed"`; the stage endpoint still transitioned to the next state (no artifact saved).
- Expected: fail closed, keep state, allow retry. Actual (before): HTTP 200 + transition.
- Root cause: transition was unconditional after `agent_factory`.
- Fix: `status != "completed"` -> HTTP 500 with the agent error; no transition.
- Regression: `tests/regression/test_final_defects.py::test_failed_stage_does_not_advance_workflow`.
- Remaining risk: low; agents are deterministic.

## Known unresolved limitations (MEDIUM)

### DEF-05 - Duplicated measurement is possible when several timestamps share one chunk (UNRESOLVED, documented)
- Area: timeline association. File: `agents/common.py` (`extract_timestamp_measurement_pairs`).
- Current behavior: a measurement is paired by textual adjacency (<=180 chars) and used at most once. If a chunk has more timestamps than measurements, the extra timestamps correctly carry no value (fixed from the old duplicate behavior).
- Remaining risk: if the text genuinely places one measurement near two timestamps, the closest wins. No cross-event value copying is performed.
- Status: mitigated, not proven perfect.

## Observations (accepted limitations)
1. OIDC / external IdP not implemented (integration-ready).
2. External signed audit checkpoint not implemented.
3. Full concurrent approval matrix and load P95/P99 at high concurrency not fully measured.
4. LLM grounding recall / false-quarantine not measured on live-model output.
5. Human usability evaluation not performed.
6. Independent validation not performed.

## Not defects
- `PARTIAL PASS` retrieval status: the frozen ground truth has 3 relevant docs/query, so P@5 0.600 / P@10 0.300 are mathematical ceilings.
- `INSUFFICIENT_EVIDENCE` / `NO_DEVIATION_DETECTED` for S6/S7/S9/S5: correct gate behavior.

---

## Reconciliation 2026-12-08 (React / pilot closure)

| ID | Severity | Area | Reproduction | Cause | Fix | Regression | Status |
|---|---|---|---|---|---|---|---|
| DEF-06 | LOW | Login UI error text | wrong password showed the generic 401 mapping instead of the backend's generic login message | global 401 mapping | login-specific presentation of the same generic message | pilot-login spec | FIXED |
| DEF-07 | MEDIUM | React workspace missing Retrieval & LLM Shadow views | those capabilities existed only in the legacy Streamlit UI | incomplete migration | new "Retrieval & Shadow" tab backed by the existing APIs | screenshot spec renders it | FIXED |
| DEF-08 | MEDIUM | Pilot session lost on reload | token kept only in React memory | no per-tab persistence | sessionStorage (never localStorage) + /auth/me re-verification | pilot-login spec survives-reload | FIXED |
| DEF-09 | LOW | Mobile horizontal overflow | grid items with min-width auto | CSS min-content | min-w-0 on grid items | Playwright mobile test | FIXED |
| DEF-10 | MEDIUM | Color contrast violations | axe-core reported serious contrast issues | muted tokens too light | darkened ink-2, sidebar and identity labels | Playwright axe test (0 serious) | FIXED |
| DEF-11 | LOW | ESLint could not run | typescript-eslint peer range <6.1 vs TypeScript 7 | tooling incompatibility | TypeScript 6.0.3 for the dev toolchain (project code unchanged) | npm run lint: 0 errors | FIXED |

Reconciled totals: **CRITICAL 0 · HIGH 0 · MEDIUM 6 (5 fixed, 1 documented DEF-05) · LOW 6 (all fixed) · UNRESOLVED 1 (DEF-05, documented) · UNREPRODUCED 0**.

### Reconciliation 2026-12-08 (release closure)

| ID | Severity | Area | Reproduction | Cause | Fix | Regression | Status |
|---|---|---|---|---|---|---|---|
| DEF-12 | MEDIUM | React blank page when served under /app | open /app; browser requested /assets/* -> 404 | Vite base was "/" but SPA is served at /app | `base: "/app/"` for production build | Playwright dashboard test | FIXED |
| DEF-13 | MEDIUM | Documents page crash | open Dokumen | frontend typed `/documents` as full Document but API returns DocumentSummary (no `versions`) | separate `DocumentSummary` type; render `version_count` | Playwright documents test + tsc | FIXED |
| DEF-14 | MEDIUM | Pilot login error text hid backend message | wrong password | global 401 mapping replaced the login detail | login-specific presentation of the same generic message | pilot-login spec | FIXED |
| DEF-15 | LOW | Pilot session lost on reload | reload after login | token only in memory | `sessionStorage` (not localStorage) + `/auth/me` re-verification | pilot-login spec reload | FIXED |

Current reconciled totals: **CRITICAL 0 · HIGH 0 · MEDIUM 8 (7 fixed, 1 documented DEF-05) · LOW 7 (all fixed) · UNRESOLVED 1 (DEF-05) · UNREPRODUCED 0**.
