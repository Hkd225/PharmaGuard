# 5. Risk Assessment

Metodologi kualitatif (severity x likelihood tanpa skor numerik yang belum ditetapkan).

| ID | Risiko | Penyebab | Konsekuensi | Kontrol yang ada | Bukti verifikasi | Residual | Status |
|---|---|---|---|---|---|---|---|
| RISK-EVD-01 | Kebocoran evidence lintas investigasi | Lookup global | Bukti kasus lain dipakai | Ownership di verifier (hyp, CAPA, timeline), scoped endpoint | test_d1_d2_d3_d4_remediation.py | MEDIUM | MITIGATED |
| RISK-EVD-02 | Ekstraksi evidence salah | Heuristik teks | Bukti salah | source_hash, verifikasi kutipan | test_d1...; test_evidence_repository | MEDIUM | PARTIAL |
| RISK-TIM-01 | Pairing measurement salah | Teks tidak terstruktur | Nilai salah waktu | Pairing per baris; abstain | test_measurement_pairing.py (false pair 0) | MEDIUM - unstructured text may require abstention | PARTIAL |
| RISK-CNF-01 | Konflik ditekan | Kata tak terkait | Kesimpulan di atas konflik | Resolusi per-kutipan, batas token/angka | test_fix2...; test_d1... | LOW | MITIGATED |
| RISK-RPT-01 | Sitasi fiktif | Halusinasi LLM | Laporan menyesatkan | Export hanya dari data tersimpan; test citation integrity | test_report_export.py | LOW | MITIGATED |
| RISK-RCA-01 | RCA salah | Heuristik | Fokus salah | Kandidat, bukan confirmed; gate | test_agents.py | MEDIUM | PARTIAL |
| RISK-CAPA-01 | CAPA tidak tepat | Template aturan | Tindakan salah | PROPOSED, mengikuti gate, manusia menyetujui | test_use_case_matrix.py | MEDIUM | PARTIAL |
| RISK-SOP-01 | SOP versi salah | Retrieval | Rujukan salah | Hanya SOP approved; advisory | test_agents.py | MEDIUM | PARTIAL |
| RISK-SEC-01 | Bypass otorisasi | Bug | Akses tidak sah | RBAC + ownership + 403 tests | test_resource_authorization.py | LOW | MITIGATED |
| RISK-AUD-01 | Manipulasi audit | Admin DB | Jejak hilang | Hash chain, atomic | test_audit_hashchain.py | MEDIUM | PARTIAL (local trust boundary) |
| RISK-DAT-01 | Kehilangan data | Crash | Data hilang | SQLite, backup/restore | test_backup_recovery.py | LOW | MITIGATED |
| RISK-PRV-01 | Provider outage | Jaringan/rate limit | Analisis LLM berhenti | Fail-safe; pipeline deterministik | provider tests | LOW | MITIGATED |
| RISK-EXP-01 | Export salah | Bug render | Laporan salah | Test PDF/DOCX + citation | test_report_export.py | LOW | MITIGATED |
| RISK-HUM-01 | Overreliance manusia | UI | Keputusan salah | Label DRAFT/PROPOSED, gate | UI tests | MEDIUM | NOT PERFORMED (usability) |
| RISK-AI-01 | AI approval bypass | Bug | Pelanggaran otoritas | assert_human_approval; 403 | test_pipeline_integrity.py | LOW | MITIGATED |

Catatan: risk tidak dihapus karena memiliki regression test.
