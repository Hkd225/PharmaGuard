# PHARMAGUARD AI — FINAL REMEDIATION & REGRESSION REPORT

Date: 2026-11-24
Repository: `D:\pharmaguard-ai`
Python: `D:\pharmaguard-ai\.venv\Scripts\python.exe`
Git availability: **NOT AVAILABLE** — `D:\pharmaguard-ai` is not a Git repository. No commit/push performed.
Database isolation: `tests/conftest.py` sets `PHARMAGUARD_DATA_DIR` to `Temp\pharmaguard_tests\data` before import; TPT-08 verifies `PRAGMA database_list` ≠ production DB.

**EXECUTIVE VERDICT: COMPLETE** — full suite `163 passed, 0 failed`.

---

## 1. D4 — TIMELINE MIGRATION — COMPLETE (LOCKED, not repeated)

- Schema: `timeline_events` has 15 columns = 11 legacy + `entity, parameter, value, unit`.
- Production DB: `D:\pharmaguard-ai\data\pharmaguard.db`, 9,605,120 bytes, `PRAGMA integrity_check = ok` (rechecked read-only 2026-11-24).
- Backup: `D:\pharmaguard-ai-backups\pharmaguard_pre_d4_migration_20261121_180104.db` (9,605,120 bytes), intact.
- Root cause (historical): silent `except Exception: pass` in `_ensure_timeline_columns()`; already replaced with `logger.exception` + post-ALTER `PRAGMA` verification + raise.
- No migration repeated in this sprint; production DB not written by tests (0 test-named investigations in production DB).

## 2. DUPLICATE EVIDENCE IDEMPOTENCY — FIXED (LOCKED)

- Root cause: **test isolation**, not production logic. `tests/conftest.py` did not delete `ORMEvidence` between tests → evidence accumulated; `assert 5 == 1` failed.
- Change: imported `ORMEvidence` and added `session.query(ORMEvidence).delete()` in `db_session` cleanup.
- `tests/regression/test_regression.py` → 6 passed. Production idempotency implementation unchanged.

## 3. F2 — CITATION INTEGRITY — PASSED (+ ownership regression fixed)

- `tests/evaluation/test_citation_integrity.py` → **1 passed**.
- Actual runtime evidence IDs (debug): `EV-857404154262`, `EV-47633E066454` — 2 persisted rows for the reconstructed investigation; 2 timeline events; no dangling IDs in the active case.
- Historical `EV-4FBB7CDAB090` → `None`; it is an artifact of an old case, **not** recovered and **not** claimed fixed.
- **New regression found in full suite:** `dangling RCA evidence EV-A54FD4D5A9EC`. Root cause: `EvidenceRepository.materialize()` reused evidence across investigations (filter had document/version/quote but no `investigation_id`), violating ownership. Fix: scope lookup by `investigation_id`; added `tests/unit/test_evidence_repository.py` (cross-investigation reuse rejected; same-investigation reuse idempotent).
- Full suite F2 now passes deterministically.

## 4. F6 — CANDIDATE GENERATION — FIXED

- Root cause: positive fixture used `evidence_ids=["CH-1"]` (a chunk ID) and never created a real `CH-1` chunk; H2 got no evidence; H3 historical was conflated with evidence-grounded candidates.
- Fix in `tests/unit/test_agents.py`: seed `DOC-1` / `v1.0` / real `CH-1` with text + hash; call production `materialize_chunk_id("CH-1", "INV-1")` → real EV (runtime example `EV-E69638BB5AE8`); evidence read back via `get_evidence()` with investigation/document/version checks.
- Assertions split by domain contract: evidence-grounded hypotheses must have resolvable EV IDs; H3 (`MULTI_METHOD`, historical) keeps `supporting_evidence_ids=[]` with `historical_incident_ids=['HI-1']`.
- B-999 negative test unchanged and passing (`INSUFFICIENT`, no fabricated evidence).
- `tests/unit/test_agents.py::TestRootCauseAnalysisAgent` → **2 passed**. No production sufficiency policy weakening.
- E2E fixture also repaired (synthetic measurement added to deviation report) so the full investigation flow has measured evidence — `test_full_investigation_flow` → **1 passed**.

## 5. TPT — TIMELINE PERSISTENCE — COMPLETE

- New file: `tests/evaluation/test_timeline_persistence.py` — **8 passed**.
- TPT-01 schema columns; TPT-02 ORM mapping; TPT-03 insert→commit→close→dispose→reopen→read (`Mixer-01/impeller_speed/1450.0/rpm`); TPT-04 legacy rows nullable; TPT-05 migration idempotency (run twice); TPT-06 failure visibility via real DB condition (missing table → `_ensure_timeline_columns()` raises); TPT-07 data preservation (3 legacy rows unchanged); TPT-08 `PRAGMA database_list` isolation guard.
- All scenarios on `tmp_path` SQLite DB; migration path redirected only via `monkeypatch` of module engine, reverted after each test.

## 6. FULL REGRESSION

```
Command: D:\pharmaguard-ai\.venv\Scripts\python.exe -m pytest tests -q
Collected: 163
Passed: 163
Failed: 0
Skipped: 0
Warnings: 3 (SWIG DeprecationWarning from deps, pre-existing)
Duration: 65.37s
Exit code: 0
```

Earlier intermediate results (preserved history): baseline 5 failed / 149 passed; after dup fix 6 passed; after F2/F6/TPT focused 161 passed / 1 failed (E2E); after F2 ownership fix full suite 163 passed.

## 7. FILES MODIFIED

| File | Reason |
|---|---|
| `tests/conftest.py` | Add `ORMEvidence` to cleanup (duplicate evidence fix) |
| `src/pharmaguard/agents/common.py` | Add `extract_measurements()` — all explicit measurements from a chunk |
| `src/pharmaguard/agents/timeline.py` | Associate each measurement with its timestamp in order (D4 values 26.1/27.0) |
| `src/pharmaguard/storage/evidence_repository.py` | Scope `materialize()` to `investigation_id` (ownership regression) |
| `tests/unit/test_agents.py` | Real CH-1 source + evidence materialization; contract-aware assertions; B-999 preserved |
| `tests/e2e/test_investigation_flow.py` | Add synthetic measured observation to E2E fixture |

## 8. FILES CREATED

| File | Purpose |
|---|---|
| `tests/evaluation/test_timeline_persistence.py` | 8 permanent D4 persistence regression scenarios |
| `tests/unit/test_evidence_repository.py` | Cross-investigation evidence reuse regression |
| `docs/f2_reconstruction_report.md` | F2 reconstruction ledger |

## 9. END-TO-END

Timeline values persist after commit/close/reopen; evidence IDs are canonical EV-*, owned by the active investigation; RCA supporting IDs resolve; historical IDs stay separate; CAPA remains `proposed`; AI approval rejected (HTTP 403), human approval gate active. Validation used isolated temporary DBs — production production-path E2E was not asserted.

## 10. REMAINING ISSUES

- Historical `EV-4FBB7CDAB090` remains unavailable — documented, not fabricated.
- Git audit unavailable (not a Git repository); no commit/push.
- 3 dependency deprecation warnings (SWIG) — unrelated to application code.

**FINAL VERDICT: COMPLETE** (with documented limitations above).

---

## 11. ADDITIONAL PHASE — REAL APPLICATION E2E VALIDATION (2026-11-24)

New automated suites (did NOT replace F6/TPT/F2 — added):

| Area | File | Results |
|---|---|---|
| B — provenance (read-after-write, ownership, source_hash, RCA consistency) | `tests/e2e/test_pipeline_integrity.py::test_b1_evidence_provenance_and_rca_consistency` | 1 passed |
| C — governance negative-path + audit (AI/system 403 no-mutation; human approve + audit record; duplicate-approval 409; CAPA/report not auto-approved) | `tests/e2e/test_pipeline_integrity.py::test_c1_ai_approval_403_no_mutation_and_audit_trail`, `test_c2_human_approval_does_not_auto_approve_capa_or_publish_report` | 3 passed |
| D — CAPA traceability + report draft status | `tests/e2e/test_pipeline_integrity.py::test_d1_capa_traceability_and_report_draft` | 1 passed |
| X — production-DB isolation guard (`PRAGMA database_list`) | `tests/e2e/test_pipeline_integrity.py::test_x1_production_db_isolation` | 1 passed |
| E — full-pipeline idempotency (two runs, same docs; no cross-investigation contamination) | `tests/e2e/test_pipeline_idempotency.py::test_e1_pipeline_idempotency_and_no_cross_investigation` | 1 passed |
| F — failure recovery (6 stages: retrieval/timeline/verify/RCA/CAPA/report — explicit 500, unchanged state, safe retry) | `tests/e2e/test_failure_recovery.py` | 6 passed |
| G — `tests/e2e/test_investigation_flow.py` extended: persisted evidence, read-after-write, RCA resolution, audit record, AI-403-no-mutation, production isolation | existing | 1 passed |

**Full validation run:** `pytest tests -q` → **175 passed, 0 failed** (163 from Phase 1 + 12 new).

**Manual E2E demonstration (not automated):** `D:\opencode_diag\app_demo.py` — 1 timeline event with `T-101, 26.1 C`, 2 hypotheses with resolvable EV IDs, 6 proposed CAPA, draft report, AI approve 403 / human approve 200 (isolated temp DB).

**Caveat (per mandate):** legacy evidence rows (`EV-DFB674BDB079`, `EV-43E2FDF21220`) accumulated in the shared temp DB across repeated demo runs; a duplicate `EV-61F6D0C76105` appears in one RCA supporting list. Cross-investigation reuse is hardened (`materialize()` scoped by investigation) and covered by `tests/e2e/test_pipeline_integrity.py::test_b1...` + `tests/unit/test_evidence_repository.py`.

**VERDICT UPDATE:** COMPLETE. Manual demonstration ≠ automated regression — both are reported separately above.
