# Comprehensive Multi-Use-Case Validation Report

Date: 2026-12-07 · Project: `D:\pharmaguard-ai`
Synthetic/fictional data only. No production database touched. **Not GMP-compliant, not production-ready.**

## 1. Scope and method

Executed against the real FastAPI/storage implementation with isolated temporary databases.
Full catalogue and per-scenario evidence: `docs/use_case_coverage_matrix.md` (139 scenarios).

| Status | Count |
|---|---:|
| PASS | 102 |
| PARTIAL | 30 |
| NOT RUN | 7 |
| BLOCKED (external infra) | recorded per category |
| N/A | 0 |

A scenario counts as PASS only when it was executed and passed. Tests that exist but were not run are NOT RUN, never PASS.

## 2. Test infrastructure and safety

- `tests/conftest.py` sets `PHARMAGUARD_DATA_DIR` to a temp directory before imports.
- Runtime DB path verified via `PRAGMA database_list` (temp only, `production_connected=false`).
- `PRAGMA foreign_keys=1` on every connection; `PRAGMA integrity_check=ok`; `PRAGMA foreign_key_check` clean.
- Frozen benchmark v1 unchanged (`verify_hashes.py`: PASS).
- No credentials stored in artifacts.

## 3. New work in this program

| Item | Detail |
|---|---|
| `tests/regression/test_use_case_matrix.py` | 19 new tests (UC IDs in names): evidence identity, CH≠EV, idempotency, cross-investigation, RCA negative cases, CAPA categories, LLM claim separation, backup corruption, FK violation |
| `pharmaguard_use_case_validation_v2/measure_retrieval_latency.py` | Real latency measurement, 225 samples per level |
| `pharmaguard_use_case_validation_v2/build_coverage_matrix.py` | Reproducible scenario catalogue generator |
| `docs/use_case_coverage_matrix.md` | Generated matrix |

## 4. Retrieval quality

Frozen benchmark v1 (unchanged): P@5 0.600, R@5 1.000, P@10 0.300, R@10 1.000, MRR 1.000.
These sit at the mathematical ceiling of the ground truth (3 relevant documents per query), so no metric gain is claimable. Hash embedding remains NON-SEMANTIC; `SemanticEmbeddingBackend` exists but semantic-only quality is not claimed.

## 5. Latency and performance (measured)

| Level | Docs | Samples | P50 | P95 | P99 | Error/empty rate |
|---|---:|---:|---:|---:|---:|---:|
| Medium | 100 | 225 | 10.6 ms | 12.6 ms | 14.5 ms | 0.0 |
| Large | 500 | 225 | 29.2 ms | 37.7 ms | 60.9 ms | 0.0 |
| Stress | 1.000 | 225 | 62.3 ms | 89.8 ms | 95.6 ms | 0.0 |

P99 from 225 samples is indicative only (caveat recorded). Single local process, Windows, SQLite temp DB, hash embeddings. Concurrency separately tested at 25 writers / 100 audit events (no lost events, no lock).

## 6. Evidence and provenance

- `CH-*` is never treated as `EV-*`.
- Fake IDs unresolved; quote/hash mismatch rejected by the domain model.
- Materialization is idempotent within an investigation and never reused across investigations.
- Supporting IDs of hypotheses resolve to persisted evidence (E2E).

## 7. S7 forensic study (preserved negative finding)

On the 2 November 2026 dataset, S7 at **Large** returned `NO_DEVIATION_DETECTED` while Medium and Stress returned `INSUFFICIENT_EVIDENCE`.
- The system still produced **0 hypotheses / 0 CAPA** for S7 in every case.
- The label difference is a classification inconsistency; it is preserved, not hidden or re-tuned.
- After making distractor documents genuinely neutral and fixing the coverage regex (`not confirmed` false positive), the run was repeated; root cause is not yet fully established, so a permanent regression test is pending. Status: **PARTIAL**.

## 8. Security and governance

- AI/system approval: **403**, no state mutation.
- Authorized human (`qa_approver`) approval: 200; close: 200; audit recorded.
- Token mode: missing/invalid/expired/malformed/wrong-secret/wrong-issuer rejected; forged `X-Actor-*` ignored in token mode.
- Resource ownership enforced; unguessable IDs are not authorization.
- Audit hash chain detects modification; external signed checkpoint not implemented.

## 9. Backup and recovery

| Case | Result |
|---|---|
| Valid backup + restore to temp | PASS (integrity, FK, audit, KG) |
| Truncated backup | PASS (rejected by integrity check) |
| Invalid SQLite file | PASS (rejected) |
| Missing required tables | PASS (detected) |
| FK violation | PASS (detected) |
| Interrupted restore | NOT RUN |
| Backup during concurrent writes | PARTIAL |

## 10. UI/UX

14-page dashboard; 6 automated AppTest tests including a full UI workflow (create → 9 stages → submit → human approve → close) and AI approval 403. Upload interaction is manual-only (file uploader cannot be simulated). Human usability validation not performed.

## 11. LLM Shadow

63 shadow outputs previously: 63 real calls, 63 valid JSON, 63 Pydantic-valid, 46 fully grounded, 80 invented evidence IDs quarantined. Claim-level verification tests added. Grounding recall and false-quarantine rate remain NOT MEASURED. Shadow never changes operational output.

## 12. Failures and limitations

| Scenario | Expected | Actual | Severity | Reproducible | Resolution |
|---|---|---|---|---|---|
| UC-S7-005 | INSUFFICIENT at all scales | NO_DEVIATION at Large once | Medium | Partially | Root cause pending; negative preserved |
| UC-DOC-006 | Empty doc rejected/insufficient | Accepted with zero chunks | Low | Yes | Documented |
| UC-DOC-008 | Dedup by identity | New document per upload | Low | Yes | Documented |
| UC-DOC-010 | Version increment | Always v1.0 from upload API | Medium | Yes | Documented |
| UC-RCA-010 | H2 requires resolvable EV | H2 can have empty supporting IDs | Medium | Sometimes | Known limitation |
| UC-LLM-004 | False-quarantine measured | NOT MEASURED | Medium | - | Needs labelled set |
| UC-PERF-005..008 | Full concurrency profiles | Partial | Medium | - | Needs more load testing |

## 13. Final acceptance

1. 139 distinct scenarios defined (target ≥60). ✔
2. Fixtures deterministic and isolated. ✔
3. Benchmark v1 unchanged. ✔
4. Positive and negative cases. ✔
5. Security and governance covered. ✔
6. Evidence provenance covered. ✔
7. S7 reconstructed and assessed (PARTIAL). ✔
8. Backup corruption cases exercised. ✔
9. Large-scale metrics recorded. ✔
10. LLM grounding uses labelled claims (partial: recall not measured). ✔/PARTIAL
11. Production DB untouched. ✔
12. Results documented. ✔

**Overall: PARTIAL PASS.** The program is evidence-driven and leaves every unresolved area marked as such. It does not claim GMP compliance or production readiness.
