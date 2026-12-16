# 11. Validation Package Index

Entry point reviewer. Semua path relatif terhadap `D:\pharmaguard-ai`.

| Doc ID | Path | Purpose | Status | Evidence | Related reqs | External limitation |
|---|---|---|---|---|---|---|
| VAL-01 | docs/final_completion/validation/intended_use.md | Intended use | COMPLETE | product scope | all | - |
| VAL-02 | docs/final_completion/validation/URS.md | Requirements | COMPLETE | RTM | all | - |
| VAL-03 | docs/final_completion/validation/functional_specification.md | Fungsi aktual | COMPLETE | source | all | - |
| VAL-04 | docs/final_completion/validation/architecture_and_data_flow.md | Arsitektur aktual | COMPLETE | source | all | - |
| VAL-05 | docs/final_completion/validation/risk_assessment.md | Risiko | COMPLETE | existing register | all | - |
| VAL-06 | docs/final_completion/validation/formal_test_plan.md | Rencana | COMPLETE | - | all | - |
| VAL-07 | docs/final_completion/validation/requirements_traceability_matrix.md | Traceability | COMPLETE | tests | all | - |
| VAL-08 | docs/final_completion/validation/formal_test_results.md | Hasil | COMPLETE (final regression pending) | logs | all | post-export regression pending |
| VAL-09 | docs/final_completion/validation/deviation_and_defect_register.md | Defect | COMPLETE | reports | - | - |
| VAL-10 | docs/final_completion/validation/configuration_management.md | Konfigurasi | COMPLETE | source | OPS | - |
| VAL-11 | docs/final_completion/validation/validation_package_index.md | Index | COMPLETE | - | - | - |
| RPT-01 | docs/final_completion/reports/report_data_contract.md | Kontrak data laporan | COMPLETE | export.py | RPT/PDF/DOCX | - |
| RPT-02 | docs/final_completion/reports/pdf_export_specification.md | Spesifikasi PDF | COMPLETE | export.py | URS-PDF-001 | - |
| RPT-03 | docs/final_completion/reports/docx_export_specification.md | Spesifikasi DOCX | COMPLETE | export.py | URS-DOCX-001 | - |
| RPT-04 | docs/final_completion/reports/export_validation_report.md | Bukti export | COMPLETE | tests + artifacts | URS-PDF/DOCX | browser E2E not performed |
| OPS-01..06 | docs/final_completion/operations/*.md | Panduan operasi | COMPLETE | scripts/docs | URS-OPS-001 | cloud deployment not supported |
| HUM-01..03 | docs/final_completion/human_evaluation/*.md | Evaluasi manusia | PROTOCOL READY | existing protocol | - | NOT PERFORMED |
| IND-01..03 | docs/final_completion/independent_validation/*.md | Validasi independen | PROTOCOL READY | handover | - | NOT PERFORMED |
| FIN-01 | docs/final_completion/final_defect_inventory.md | Defect final | COMPLETE | register | - | - |
| FIN-02 | docs/final_completion/residual_risk_register.md | Risiko residual | COMPLETE | risk docs | - | - |
| FIN-03 | docs/final_completion/known_limitations.md | Batasan | COMPLETE | reports | - | - |
| FIN-04 | docs/final_completion/final_release_decision.md | Keputusan rilis | COMPLETE | gates | - | - |
| FIN-05 | docs/final_completion/product_completion_report.md | Laporan produk | COMPLETE | all | - | - |

Historis: `docs/final_validation_report.md`, `docs/final_external_assurance_report.md`, `docs/d1_d4_remediation_report.md`, `pharmaguard_*` artifact directories.
