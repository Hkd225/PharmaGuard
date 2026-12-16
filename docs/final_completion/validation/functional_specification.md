# 3. Functional Specification

Ringkas dan mengacu ke source aktual. Bila perilaku tidak dapat diverifikasi, ditandai NOT ESTABLISHED.

| Area | Fungsi | Input | Output | Persisted | Authorization | API | UI | Test |
|---|---|---|---|---|---|---|---|---|
| Auth | Login lokal | username/password | bearer HS256 | local_users | publik (rate limit belum) | POST /auth/login | form pilot | test_local_accounts.py |
| Auth | OIDC BFF | code/state | session cookie | external_identities | publik callback | /auth/oidc/* | tombol SSO | test_oidc_flow.py |
| Investigation | Create | title, description, docs | Investigation | investigations | create_investigation | POST /investigments | wizard | test_investigation_flow.py |
| Investigation | Associate docs | document_ids | status document_collection | investigations | transition | POST /investigments/{id}/documents | workspace | test_document_association.py |
| Documents | Upload | file | Document draft | documents, versions, chunks | upload_document | POST /documents | Dokumen | test_ingestion.py |
| Evidence | Materialize | chunk | EV-* | evidence | run_agents | internal | Bukti | test_evidence_repository.py |
| Evidence | Verify ownership | EV id | checks | - | run_agents | run-verify | detail | test_d1_d2_d3_d4_remediation.py |
| Timeline | Reconstruct | chunks | TimelineEvent | timeline_events | run_agents | run-timeline | Kronologi | test_measurement_pairing.py |
| Conflicts | Detect/resolve | timeline + quotes | findings | via gate output | run_agents | run-rca | Konflik | test_fix2_conflict_coverage.py |
| RCA | Hypotheses | timeline/docs | kandidat | root_cause_hypotheses | run_agents | run-rca | RCA | test_agents.py |
| CAPA | Recommendations | hypotheses | proposed CAPA | capa_recommendations | run_agents | run-capa | CAPA | test_use_case_matrix.py |
| SOP | Consistency | CAPA | status + refs | agent output | run_agents | run-sop-consistency | SOP | test_agents.py |
| Review | Human decision | action | status | investigations, audit | qa_approver | /approve /reject /close | review | test_pipeline_integrity.py |
| Report | Markdown | artifacts | InvestigationReport | reports | run_agents | run-report | Laporan | test_investigation_flow.py |
| Export | PDF | persisted data | application/pdf | tidak ada record baru | read + ownership | GET /report.pdf | tombol | test_report_export.py |
| Export | DOCX | persisted data | WordprocessingML | tidak ada record baru | read + ownership | GET /report.docx | tombol | test_report_export.py |
| Audit | Hash chain | events | chain | audit_events | view_audit_log | /audit | Audit | test_audit_hashchain.py |

Catatan: error behavior mengikuti FastAPI (401/403/404/409/422/500) seperti yang diuji. Detail API lengkap ada di `/docs` saat server berjalan.
