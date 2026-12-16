# 9. Deviation and Defect Register

| ID | Defect as reported | Impact | Root cause | Remediation | Regression | Status |
|---|---|---|---|---|---|---|
| D1 | Unrelated 'corrected' text resolved a measurement conflict | Gate could flip to SUFFICIENT | Global regex over concatenated quotes | Per-finding, per-quote resolution | test_d1_* | FIXED |
| D2 | Evidence from INV-A accepted in INV-B | Cross-investigation leakage | Only global existence checked | Ownership checks + scoped endpoint | test_d2_* | FIXED |
| D3 | Single-source discrepancy suppressed | Material conflict hidden | Source-count suppression rule | Removed suppression | test_d3_* | FIXED |
| D4 | `Request` annotation without import | Compatibility risk | Missing import | Explicit import | test_d4_* | FIXED |
| PG-RA-01 | `T-101` matched `T-1010` | False resolution | Substring entity match | Token-boundary regex | test_pg_ra_01_* | FIXED |
| PG-RA-02 | `9.4` matched `19.4` | False resolution | Substring numeric match | Numeric-boundary regex | test_pg_ra_02_* | FIXED |
| PG-RA-03 | Gate flipped to SUFFICIENT | Critical evidence error | Consequence of pg-ra-01/02 | Boundary fixes | test_pg_ra_03_* | FIXED |
| PG-RA-04 | Ownership not checked for CAPA/timeline | Cross-investigation leakage | Verifier only checked hypotheses | Extended checks | test_pg_ra_04_* | FIXED |
| PG-E2E-01 | Document association not persisted | Workflow lost documents | `save_investigation` only in else branch | Persist before transition | test_document_association.py | FIXED |
| PG-EXP-01 | Artifact generator shell exit code 1 | Misleading status | PowerShell treats stderr warning as error | Documented; artifacts verified | export tests | ACCEPTED (artifacts valid) |
| PG-EXP-02 | Browser download E2E absent | UI download unverified in browser | Not implemented in mandate scope | Documented | - | ACCEPTED LIMITATION |

Fixtures lama yang diubah: `test_resolved_conflict_can_proceed` (kalimat eksplisit) - alasan tercatat di `docs/d1_d4_remediation_report.md`. Laporan hy4 historis tidak diubah.
