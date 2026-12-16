# Residual Risk Register

Updated: 2026-12-07 · Project: `D:\pharmaguard-ai`
Status vocabulary: CLOSED · MITIGATED · PARTIALLY MITIGATED · BLOCKED · NOT IMPLEMENTED · NOT PERFORMED · ACCEPTED LIMITATION.
A risk is never CLOSED because a design document exists.

| ID | Risk | Initial state | Confirmed cause / finding | Impact | Mitigation (this phase) | Test coverage | Evidence | Remaining exposure | External dependency | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| R01 | OIDC / external identity provider | Not implemented | Only local HS256 token mode exists | Identity is prototype-grade | Token mode hardened (iss/exp/sig/role), legacy explicit | `tests/regression/test_auth_rbac.py`, `test_auth_token_mode.py` | auth results | No OIDC/JWKS/discovery; no real IdP | Yes (IdP) | **PARTIALLY MITIGATED** - OIDC verifier + local test-IdP protocol tests pass; real external provider NOT MEASURED |
| R02 | External signed audit checkpoint | Not implemented | Local hash chain only | DB admin can rewrite full chain | Threat model documented; key-separation rule | `test_audit_hashchain.py` | audit results | No external trust anchor or storage | Yes (KMS/storage) | **PARTIALLY MITIGATED** - signed Ed25519 checkpoint implemented and tested locally; external trust destination NOT CONFIGURED |
| R03 | Approval idempotency & concurrency | Partial | Commit-per-helper; no idempotency key; full races untested | Double approval risk | `Idempotency-Key` records in same transaction; atomic conditional transition | `tests/regression/test_approval_idempotency.py` (6) | idempotency results | SQLite serializes writes; no distributed locking | No | **MITIGATED** - idempotency + atomic transition + real HTTP races (approve vs reject, double close, same key, system vs human) pass |
| R04 | P50/P95/P99 load tests | Incomplete | No percentile measurement | Unknown latency | Retrieval latency measured (225 samples/level) | `pharmaguard_use_case_validation_v2/measure_retrieval_latency.py` | `latency_*.json` | Stage-by-stage percentiles at 50 workers not measured | No | **PARTIALLY MITIGATED** |
| R05 | LLM grounding recall / false quarantine | Not measured | No labeled set | Over-trust risk | Frozen 24-claim labeled set; precision/recall/FAR/FQR measured for verifier | `pharmaguard_grounding_eval_v1/evaluate_grounding.py` | `grounding_eval_results.json` | Live-model evaluation BLOCKED without provider quota | Partially (provider) | **PARTIALLY MITIGATED** |
| R06 | Corrupted backup variants | Partially tested | No safe restore utility | Recovery risk | `storage/backup.py` validate+restore; 9 tests (empty/invalid/truncated/missing table/FK/production-target/existing target/source-safe) | `tests/regression/test_backup_recovery.py` | backup results | Interrupted restore not simulated | No | **MITIGATED** |
| R07 | Large-scale semantic retrieval | Partial | No live semantic provider | Retrieval quality uncertainty | Semantic backend + retrieval modes + honest hash fallback | `test_retrieval.py`, benchmark v1 | retrieval results | Semantic quality at scale not fully measured | Optional (model) | **PARTIALLY MITIGATED** |
| R08 | S7 Large classification inconsistency | Unresolved | Explicit conflict language did not block when only one side retrieved | Wrong label (`NO_DEVIATION`) | Generic explicit-conflict signal → INSUFFICIENT unless resolved | `test_fix2_conflict_coverage.py` (4 new) | S7 E2E M/L/S | Exact original 2 Nov run cause not definitively proven | No | **MITIGATED** (consistency verified; historical cause preserved) |
| R09 | Dashboard human usability | Not performed | No participants | Usability unknown | 14-page workspace; 6 AppTest tests | `test_dashboard_apptest.py`, `test_dashboard_workflow_apptest.py` | `pharmaguard_ui_ux/` | No human evaluation | Human participants | **NOT PERFORMED** |
| R10 | Independent external validation | Not performed | Same operator/environment | Trust | Evaluator handover v2 | Handover docs | `pharmaguard_evaluator_handover*` | No independent evaluator | Independent org | **NOT PERFORMED** |
| R11 | Privileged DB admin can rewrite chain | Known | Local trust boundary | Tamper undetected | Threat model + separation-of-duties guidance | `test_audit_hashchain.py` | threat model | Cannot be solved in application code alone | Yes (org controls) | **ACCEPTED LIMITATION** |
| R12 | faiss-cpu / numpy undeclared | Confirmed in pyproject | Direct imports without declaration | Unreproducible install | Declared in `pyproject.toml`; fresh isolated venv verified | fresh-env install | dependency results | None observed | No | **CLOSED** |

## Cross-risk notes
- R01 shares the role/ownership model with R03; OIDC must not bypass `assert_human_approval`.
- R02 depends on R11's trust boundary: only an external anchor helps.
- R05 and R07 both depend on provider availability; neither is claimed complete.
- R03's idempotency records are part of the same transaction as audit, so a rollback never leaves a false success record.

## What this register does NOT claim
- Not a statement that the system is secure or GMP-compliant.
- MITIGATED means tested controls exist; it does not mean the risk is eliminated.
