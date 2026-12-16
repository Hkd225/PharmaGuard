# 2. User Requirements Specification

Status per requirement dicatat dari bukti nyata (lihat RTM). Tidak ada requirement yang dibuat demi jumlah.

| ID | Title | User need | Requirement | Acceptance criteria | Priority | Method | Status |
|---|---|---|---|---|---|---|---|
| URS-AUTH-001 | Login akun lokal | QA perlu identitas sah | Login username/password; password scrypt; role dari DB | Token valid; password salah 401 | Must | Test | PASS |
| URS-AUTH-002 | RBAC | Akses sesuai peran | PolicyEngine menolak aksi di luar peran | Investigator tidak bisa approve | Must | Test | PASS |
| URS-AUTH-003 | Resource ownership | Isolasi investigasi | Aktor non-owner ditolak pada resource | 403 untuk investigasi milik orang lain | Must | Test | PASS |
| URS-AUTH-004 | Human-only approval | Keputusan Quality oleh manusia | Hanya qa_approver manusia dapat approve/reject/close | AI/system 403 tanpa mutasi | Must | Test | PASS |
| URS-INV-001 | Buat investigasi | Memulai kasus | POST /investigments menghasilkan INV-* dan audit | 200 + ID server | Must | Test | PASS |
| URS-INV-002 | Asosiasi dokumen tersimpan | Agen butuh dokumen | POST /documents menyimpan document_ids | GET mengembalikan ID yang sama | Must | Test | PASS |
| URS-INV-003 | Persistensi setelah restart | Data tidak hilang | Investigasi + artefak dapat dibuka setelah API restart | Counts identik setelah 2 restart | Must | Demonstration | PASS |
| URS-DOC-001 | Upload & validasi file | Dokumen sumber masuk | Hanya PDF/DOCX/CSV/TXT <= 50MB | Ditolak jika ekstensi/ukuran salah | Must | Test | PASS |
| URS-DOC-002 | Identitas versi dokumen | Versi tidak tertukar | DocumentVersion immutable + sha256 | Versi lama tidak berubah | Must | Test | PASS |
| URS-EVD-001 | Provenance evidence | Bukti dapat ditelusur | EV-* menyimpan dokumen, versi, kutipan, source_hash | Field wajib terisi/terverifikasi | Must | Test | PASS |
| URS-EVD-002 | Kepemilikan evidence | Tidak bocor antar kasus | Evidence hanya valid untuk investigasi pemiliknya | Verifier FAILED untuk evidence asing | Must | Test | PASS |
| URS-EVD-003 | Tanpa lookup global | Tidak ada bypass | /evidence/exists wajib investigation_id | exists=false untuk investigasi lain | Must | Test | PASS |
| URS-TIM-001 | Kronologi & pairing | Waktu-nilai benar | Pairing hanya dalam satu baris struktur; ambigu abstain | Tidak ada asosiasi lintas baris | Must | Test | PASS |
| URS-CNF-001 | Penanganan konflik | Konflik tidak disembunyikan | Konflik spesifik-kutipan; unresolved memblokir | Kalimat tak terkait tidak resolve | Must | Test | PASS |
| URS-RCA-001 | Hipotesis RCA | Kandidat penyebab | Hipotesis kandidat dengan evidence pendukung | Tidak mengklaim confirmed tanpa bukti | Must | Test | PASS |
| URS-CAPA-001 | Usulan CAPA | Tindakan terarah | CAPA hanya PROPOSED dan mengikuti gate | Tidak dibuat bila gate memblokir | Must | Test | PASS |
| URS-SOP-001 | Konsistensi SOP | SOP relevan diperiksa | Hasil advisory dengan referensi SOP | Tidak mengklaim kepatuhan penuh | Must | Test | PASS |
| URS-REV-001 | Alur review manusia | Keputusan tercatat | submit-review -> approve/reject -> close; audit | Transisi sah saja | Must | Test | PASS |
| URS-RPT-001 | Laporan Markdown | Draf laporan | Report DRAFT dari data tersimpan | Tidak overclaim | Must | Test | PASS |
| URS-PDF-001 | Export PDF | Laporan dapat dibagikan | PDF nyata dari data kanonik, sitasi asli | PDF valid + section wajib | Must | Test | PASS |
| URS-DOCX-001 | Export DOCX | Laporan dapat diedit | DOCX native editable | ZIP/XML valid + tabel | Must | Test | PASS |
| URS-UI-001 | Unduh export dari browser | Pengguna mengunduh file | Tombol PDF/DOCX mengunduh file nyata | File terunduh + valid | Should | Test (browser) | NOT TESTED |
| URS-AUD-001 | Integritas audit | Jejak tidak dimanipulasi | Hash chain + verifikasi | Perubahan terdeteksi | Must | Test | PASS |
| URS-BKP-001 | Backup & restore | Pemulihan data | Backup tervalidasi; restore ke target baru | Backup rusak ditolak | Must | Test | PASS |
| URS-OPS-001 | Startup/shutdown | Operasi harian | Launcher start/stop aman | Port dilepas setelah stop | Must | Demonstration | PASS |
| URS-EXT-001 | OIDC eksternal | Identitas organisasi | Validasi token dari IdP nyata | Login nyata berhasil | Should | Test | BLOCKED |
| URS-EXT-002 | Checkpoint eksternal | Immutability independen | KMS/S3 nyata | Upload + verifikasi independen | Should | Test | BLOCKED |

## Ringkasan

- Total: **27**
- PASS: **24**
- PARTIAL: **0**
- NOT TESTED: **1**
- BLOCKED: **2**
- Coverage (PASS/total): **88.9%**

Requirement eksternal (URS-EXT-*) berstatus BLOCKED karena IdP/AWS nyata tidak tersedia; implementasi lokal dan contract test tersedia.
