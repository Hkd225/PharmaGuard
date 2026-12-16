# 7. Requirements Traceability Matrix

Bukti hanya dari source/test/report yang benar-benar ada. Sumber file bukan bukti PASS.

| Req ID | Summary | Implementation | Test ID | Test file | Expected | Actual | Evidence | Status |
|---|---|---|---|---|---|---|---|---|
| URS-AUTH-001 | Login akun lokal | `api/auth_routes.py; api/auth.py` | test_login_success_returns_token_with_db_role | `tests/regression/test_local_accounts.py` | 200 + token role DB | PASS (8 test akun lokal) | full_regression 410/395 baseline | PASS |
| URS-AUTH-002 | RBAC | `governance/policy.py` | test_ai_system_cannot_approve | `tests/regression/test_resource_authorization.py` | 403 | PASS | focused tests | PASS |
| URS-AUTH-003 | Resource ownership | `governance/policy.py require_resource_access` | test_investigator_cannot_access_other_investigation | `tests/regression/test_resource_authorization.py` | 403 | PASS | focused tests | PASS |
| URS-AUTH-004 | Human-only approval | `api/investiguations.py; governance/permissions.py` | test_ai_approval_403_no_mutation | `tests/e2e/test_pipeline_integrity.py` | 403 + status tetap | PASS | e2e report | PASS |
| URS-INV-001 | Buat investigasi | `api/investiguations.py` | test_full_investigation_flow | `tests/e2e/test_investigation_flow.py` | 200 INV-* | PASS | e2e | PASS |
| URS-INV-002 | Asosiasi dokumen tersimpan | `api/investiguations.py` | test_association_persists_document_ids | `tests/regression/test_document_association.py` | document_ids=[doc] | PASS | PG-E2E-01 regression | PASS |
| URS-INV-003 | Persistensi setelah restart | `storage/sqlite.py` | run_pilot_restart_validation | `pharmaguard_pilot_validation/run_pilot_restart_validation.py` | accepted=true | PASS (accepted=true) | pilot_restart_results.json | PASS |
| URS-DOC-001 | Upload & validasi file | `ingestion/pipeline.py; api/documents.py` | test_ingestion | `tests/unit/test_ingestion.py` | terima/tolak sesuai aturan | PASS | unit | PASS |
| URS-DOC-002 | Identitas versi dokumen | `domain/models/document.py` | test_document_version_models | `tests/unit/test_domain_models.py` | validasi versi | PASS | unit | PASS |
| URS-EVD-001 | Provenance evidence | `storage/evidence_repository.py` | test_uc_evd_008/009 | `tests/regression/test_d1_d2_d3_d4_remediation.py` | hash mismatch ditolak | PASS | regression | PASS |
| URS-EVD-002 | Kepemilikan evidence | `verification/engine.py` | test_d2_cross_investigation_evidence_fails_verification | `tests/regression/test_d1_d2_d3_d4_remediation.py` | FAILED check | PASS | D2 + PG-RA-04 | PASS |
| URS-EVD-003 | Tanpa lookup global | `api/evidence.py` | test_d2_scoped_exists_endpoint | `tests/regression/test_d1_d2_d3_d4_remediation.py` | false | PASS | D2 | PASS |
| URS-TIM-001 | Kronologi & pairing | `agents/common.py; agents/timeline.py` | test_pairing_metrics_on_adversarial_suite | `tests/regression/test_measurement_pairing.py` | false pairs=0 | PASS (27 test) | pairing log | PASS |
| URS-CNF-001 | Penanganan konflik | `agents/conflict.py; agents/sufficiency.py` | test_d1_unrelated_correction_does_not_resolve | `tests/regression/test_d1_d2_d3_d4_remediation.py` | resolved=False | PASS | D1 + PG-RA | PASS |
| URS-RCA-001 | Hipotesis RCA | `agents/root_cause.py` | TestRootCauseAnalysisAgent | `tests/unit/test_agents.py` | candidate + evidence | PASS | unit | PASS |
| URS-CAPA-001 | Usulan CAPA | `agents/capa.py` | test_uc_capa_003/005 | `tests/regression/test_use_case_matrix.py` | proposed | PASS | regression | PASS |
| URS-SOP-001 | Konsistensi SOP | `agents/sop_consistency.py` | test_full_investigation_flow | `tests/e2e/test_investigation_flow.py` | status + refs | PASS | e2e | PASS |
| URS-REV-001 | Alur review manusia | `orchestration/workflow.py` | test_full_workflow_through_ui | `tests/regression/test_dashboard_workflow_apptest.py` | status closed | PASS | UI workflow | PASS |
| URS-RPT-001 | Laporan Markdown | `agents/report.py` | test_full_investigation_flow | `tests/e2e/test_investigation_flow.py` | draft | PASS | e2e | PASS |
| URS-PDF-001 | Export PDF | `reporting/export.py` | test_pdf_export_is_real_and_cited | `tests/regression/test_report_export.py` | %PDF + teks | PASS | export_validation_report.md | PASS |
| URS-DOCX-001 | Export DOCX | `reporting/export.py` | test_docx_export_is_real_editable_document | `tests/regression/test_report_export.py` | document.xml + w:tbl | PASS | export_validation_report.md | PASS |
| URS-UI-001 | Unduh export dari browser | `frontend-web/src/features/investigations/detail-sections.tsx` | playwright export download | `(belum ada)` | file valid | NOT TESTED | mandat: BROWSER DOWNLOAD E2E - NOT PERFORMED | NOT TESTED |
| URS-AUD-001 | Integritas audit | `governance/audit_chain.py` | test_tamper_modified_event_detected | `tests/regression/test_audit_hashchain.py` | not ok | PASS | hashchain log | PASS |
| URS-BKP-001 | Backup & restore | `storage/backup.py` | test_valid_backup_and_restore | `tests/regression/test_backup_recovery.py` | restore_ok | PASS | backup log | PASS |
| URS-OPS-001 | Startup/shutdown | `scripts/run_pharmaguard_demo.ps1` | manual cycle | `docs/final_completion/operations/installation_guide.md` | API 200, port free | PASS (2 siklus) | reported cycles | PASS |
| URS-EXT-001 | OIDC eksternal | `providers/oidc.py; api/oidc_flow.py` | test_full_login_sets_session_cookie | `tests/regression/test_oidc_flow.py` | 303 + session | BLOCKED - real IdP not configured (local test IdP passes) | PHARMAGUARD_OIDC_ISSUER/CLIENT_ID/SECRET required | BLOCKED |
| URS-EXT-002 | Checkpoint eksternal | `governance/checkpoint_adapters.py` | test_kms_signer_uses_raw_message_and_ed25519 | `tests/regression/test_checkpoint_adapters.py` | contract | BLOCKED - no AWS account (contract tests pass) | AWS account/KMS/S3 required | BLOCKED |

## Ringkasan

| Status | Jumlah |
|---|---|
| Total requirement | 27 |
| PASS | 24 |
| PARTIAL | 0 |
| NOT TESTED | 1 |
| BLOCKED | 2 |
| Coverage (PASS/total) | 88.9% |

Catatan:
- Browser download E2E **NOT TESTED** (bukan PASS).
- OIDC/AWS eksternal **BLOCKED**; test lokal tidak dianggap integrasi eksternal.
- Persistensi restart memakai bukti artefak eksekusi, bukan test pytest tunggal.
