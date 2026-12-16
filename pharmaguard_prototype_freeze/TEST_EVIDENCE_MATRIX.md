# Test evidence matrix
| Klaim | Test/Eksperimen | Artefak | Status |
|---|---|---|---|
| Regression 238/0/0 | pytest full | regression_results / freeze base | VERIFIED (this run) |
| E2E 27/243 | E2E M/L/S | e2e_results | VERIFIED (prior actual) |
| S1–S9 | scenario tests | e2e_results | VERIFIED |
| S5/S6/S7/S9 | gate tests | regression | VERIFIED |
| Conflict/coverage | test_fix2... | regression | VERIFIED |
| Resource authz | test_resource_authorization | pharmaguard_residual_risk_closure | VERIFIED |
| Human-only approval | governance | regression | VERIFIED |
| Audit atomic | failure injection | regression | VERIFIED |
| Hash chain | test_audit_hashchain | regression | VERIFIED |
| DB isolation | PRAGMA | database_isolation | VERIFIED |
| FK | test_fk | regression | VERIFIED |
| KG | test_kg | regression | VERIFIED |
| Backup/restore | reliability | backup_restore | VERIFIED |
| Retrieval | controlled v1 | benchmark_comparison | VERIFIED |
| LLM shadow | real Hermes + tests | llm_* | VERIFIED / PARTIAL grounding |
| Concurrency | atomic + sqlite | concurrency | PARTIALLY VERIFIED |
| OIDC | none | — | NOT IMPLEMENTED |
| External checkpoint | none | — | NOT IMPLEMENTED |
| Approval concurrency full | atomic | partial | PARTIALLY VERIFIED |
| Dashboard 3 views | audit | dashboard | NOT IMPLEMENTED |
