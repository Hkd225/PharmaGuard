# D1-D4 Remediation Report

Date: 2026-12-16 · Repository: `D:\pharmaguard-ai`
Historical hy4 audit report is preserved unchanged; this is the post-remediation record.

## Summary
| ID | Original finding (hy4) | Root cause | Fix | Regression | Re-audit |
|---|---|---|---|---|---|
| D1 | Unrelated "corrected" text resolved a measurement conflict and flipped the gate | Resolution regex was applied to all quotes joined into one string, then to every finding | Per-finding, per-quote resolution: a sentence resolves a finding only if it references that finding's entity or a conflicting value, evaluated inside a single quote (never concatenated) | `test_d1_*` (5) | PENDING |
| D2 | Evidence owned by INV-A accepted silently in INV-B | Verifier checked only global existence; `/evidence/exists` was unscoped | Verifier checks `investigation_id` ownership for supporting and contradicting IDs and records a FAILED check; `/evidence/exists` now requires `investigation_id` and returns scoped existence | `test_d2_*` (2) | PENDING |
| D3 | Two incompatible values from one source suppressed by the "needs 2 sources" filter | Source count was used as a suppression rule | Removed source-count suppression; grouping identity (entity, parameter, unit, timestamp) already distinguishes separate readings/sensors/times | `test_d3_*` (3) | PENDING |
| D4 | `Request` used in an annotation without import | Missing import (works on 3.14 only due to deferred annotations) | Explicit `from fastapi import ... Request` | `test_d4_*` (1) | PENDING |

## Changed files
- `src/pharmaguard/agents/conflict.py` - per-quote resolution, removal of source-count suppression.
- `src/pharmaguard/agents/sufficiency.py` - explicit-conflict branch uses per-finding resolution.
- `src/pharmaguard/verification/engine.py` - ownership checks.
- `src/pharmaguard/api/evidence.py` - scoped existence endpoint.
- `src/pharmaguard/main.py` - explicit `Request` import.
- `tests/regression/test_d1_d2_d3_d4_remediation.py` - new (10 tests).
- `tests/regression/test_fix2_conflict_coverage.py` - one fixture made explicit (entity + superseded value); it previously encoded the unsafe global-resolution behavior.

## Notes on test change
`test_resolved_conflict_can_proceed` previously passed a resolution sentence that named no measurement. Under the new contract that must NOT resolve. The fixture now names the entity and the superseded value, so the test still verifies that a genuine, specific correction allows proceeding, while `test_d1_unrelated_correction_does_not_resolve` covers the negative case.

## Focused results
- `test_fix2_conflict_coverage.py` + `test_d1_d2_d3_d4_remediation.py`: **25 passed**.
- Keyword-focused sweep (conflict/sufficiency/evidence/timeline/measurement/startup): 97 passed, 1 failed before the fixture update (documented above).

## Full regression
Recorded in the final message of this sprint (single suite at a time).

## Residual limitations
- Correction detection remains a deterministic text heuristic limited to a single quote sentence; it is conservative (abstains when not specific).
- Evidence sharing across investigations is not supported; cross-owner references are always FAILED.
- Conflict identity is the measurement grouping key; there is no separate persisted conflict entity/table.

---

## Post-re-audit fixes (PG-RA-01..04, hy4-flash-free re-audit)

The same-model re-audit returned **CONDITIONAL PASS** with four new bypasses:

| ID | Severity | Cause | Fix | Regression |
|---|---|---|---|---|
| PG-RA-01 | High | Entity matched as substring (`T-101` in `T-1010`) | Token-boundary regex for the entity | `test_pg_ra_01_*` |
| PG-RA-02 | High | Numeric value matched as substring (`9.4` in `19.4`) | Numeric-boundary regex for each conflicting value | `test_pg_ra_02_*` |
| PG-RA-03 | Critical | The two above could flip the gate to SUFFICIENT | Covered by the boundary fixes; gate test asserts INSUFFICIENT | `test_pg_ra_03_*` |
| PG-RA-04 | High | Ownership checked only for hypotheses | `verify_investigation` now also checks CAPA supporting evidence and timeline `evidence_ids` | `test_pg_ra_04_*` |

Re-audit result is preserved verbatim in the subagent session; the historical hy4 report was not edited.

Full regression after these fixes is recorded in the final message of the sprint.

Residual: correction detection is still a deterministic single-quote sentence heuristic (conservative). No shared-evidence mechanism exists across investigations.
