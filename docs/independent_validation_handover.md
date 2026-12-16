# Independent Validation Handover

Status: handover package ready · **INDEPENDENT VALIDATION: NOT PERFORMED**.
No external evaluator has been engaged, so no independent findings exist.

## Why independence matters
The developer (and any AI assistant used by the developer) cannot independently validate its own implementation. Independence requires a different person/organization with separate environment and no authorship of the majority of tests.

## Package contents
1. Intended use and out-of-scope use: `pharmaguard_prototype_freeze/INTENDED_USE_AND_LIMITATIONS.md`.
2. Architecture: `docs/ui_architecture.md`, `docs/architecture.md`.
3. Data flows and database separation: Demo/Pilot/Production paths (see `docs/PRODUCT_MANUAL.md`).
4. Security architecture: `src/pharmaguard/api/` (actor, auth, oidc_flow), `tests/regression/test_auth_*.py`, `test_resource_authorization.py`.
5. OIDC configuration: `docs/oidc_external_provider_setup.md`.
6. Audit checkpoint design: `docs/audit_checkpoint.md`, `docs/external_audit_checkpoint_setup.md`.
7. Evidence provenance model: `src/pharmaguard/storage/evidence_repository.py`, `docs/final_defect_inventory.md`.
8. Sufficiency gate: `src/pharmaguard/agents/sufficiency.py`, `tests/regression/test_fix2_conflict_coverage.py`.
9. Measurement pairing: `docs/measurement_pairing_assurance.md`, `tests/regression/test_measurement_pairing.py`.
10. Retrieval design: `src/pharmaguard/retrieval/`, `pharmaguard_synthetic_e2e/controlled_benchmark_v1/`.
11. Test suite: `tests/` (run with `pytest`).
12. External corpus manifest: `pharmaguard_external_validation_corpus_v1/manifest/`, `docs/external_test_corpus.md`.
13. Ground truth: frozen benchmark v1 and the corpus query mapping.
14. Known defect history: `docs/final_defect_inventory.md`.
15. Residual risk register: `docs/residual_risk_register.md`.
16. Source hashes: `pharmaguard_prototype_freeze/SOURCE_MANIFEST.json`.
17. Reproduction commands: `docs/QUICKSTART.md`, `docs/running_the_demo.md`.
18. Environment requirements: Python 3.14, Node 20+, Windows/Linux.
19. Backup and recovery: `src/pharmaguard/storage/backup.py`, `docs/PRODUCT_MANUAL.md`.
20. Demo/Pilot limitations: `docs/PRODUCT_MANUAL.md`, `docs/RELEASE_CHECKLIST.md`.

## Evaluator profile
Not an implementation author; not the author of the majority of tests; has software assurance and pharmaceutical Quality knowledge; can inspect source and artifacts, choose independent samples, rerun critical tests, challenge provenance, review failure handling and access controls, and report both positive and negative findings.

## Expected final report
Scope, method, environment, evidence examined, tests rerun, independent scenarios, findings with severity and reproducibility, residual risk, and an explicit independence statement.

## Important
This would be **software assurance**, not regulatory/GMP validation, unless a formal regulatory process is separately established. Evaluator findings must not be edited to improve the verdict.
