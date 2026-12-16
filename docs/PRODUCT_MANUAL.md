# PharmaGuard AI - Product Manual

> **Antarmuka utama: React SPA di `http://127.0.0.1:8000/app`** (disajikan FastAPI).
> Halaman Streamlit lama bersifat LEGACY dan tidak lagi dinyalakan launcher.
> Semua akses data tetap melalui API; tidak ada akses database langsung dari UI.

Versi dokumen: 2026-12-08 · Prototipe sintetis. **Bukan production-ready, bukan GMP-compliant, bukan pengganti investigator/QA/QMS.**

## 1. Tujuan
PharmaGuard membantu tim Quality menyiapkan investigasi penyimpangan GMP: mengumpulkan bukti yang dapat ditelusuri, menyusun kronologi, membandingkan riwayat, mengusulkan hipotesis akar penyebab dan CAPA, memeriksa kesesuaian SOP, dan menyusun draf laporan. AI hanya menganalisis dan mengusulkan; keputusan tetap pada manusia.

## 2. Mode aplikasi
| Mode | Database | Penggunaan |
|---|---|---|
| **Demo/Training** | `%LOCALAPPDATA%\PharmaGuardAI\demo\data` (terisolasi) | Belajar, demonstrasi, ulang skenario sintetis |
| **Pilot/Operational** | `%LOCALAPPDATA%\PharmaGuardAI\pilot\data` (persisten, terpisah) | Investigasi nyata dalam pilot terkendali |
Keduanya bukan sistem GMP production. Demo dan Pilot tidak pernah tercampur dan tidak ada fallback diam-diam di antaranya. Database produksi `D:\pharmaguard-ai\data\pharmaguard.db` tidak pernah menjadi target demo/pilot/test.

Menjalankan:
```powershell
# Demo
powershell -ExecutionPolicy Bypass -File scripts\run_pharmaguard_demo.ps1
# Pilot
powershell -ExecutionPolicy Bypass -File scripts\run_pharmaguard_demo.ps1 -Mode pilot
# Hentikan (sesuai mode)
powershell -ExecutionPolicy Bypass -File scripts\stop_pharmaguard_demo.ps1 -Mode pilot
```

## 3. Alur kerja yang didukung
Upload dokumen -> buat investigasi -> jalankan 9 tahap -> tinjau bukti/kronologi/RCA/CAPA/SOP -> draf laporan -> ajukan review manusia -> approve/reject -> tutup -> audit.

## 4. Peran pengguna
| Role | Kewenangan |
|---|---|
| qa_investigator | buat/jalankan investigasi, ajukan review |
| qa_reviewer | baca, review, ajukan review |
| qa_approver | **satu-satunya** yang dapat approve/reject/close |
| qa_auditor | read-only, termasuk audit |
| it_admin | dokumen, baca |
| system (AI) | jalankan agent; **tidak dapat approve** |

## 5. Login
Mode lokal: token Bearer HS256 divalidasi server (issuer, expiry, signature). Mode demo menggunakan identitas demo di sidebar yang jelas berlabel prototipe. OIDC belum diimplementasikan; real IdP belum diuji.

## 6. Dashboard utama (Ringkasan)
Menampilkan panduan awal (onboarding), metrik workspace dari API, daftar investigasi, dan aksi cepat: buat investigasi, buka Demo Center, panduan pengguna, antrian review.

## 7. Membuat investigasi
Halaman Investigasi: isi judul, deskripsi deviasi, prioritas, dokumen, batch/equipment, konfirmasi. ID dibuat server (`INV-...`). Duplikasi dicegah.

## 8. Mengelola dokumen
Halaman Dokumen: upload PDF/DOCX/CSV/TXT (maks 50 MB), status ingestion, perpustakaan dokumen dengan pencarian/filter, detail dokumen via API, approval versi SOP (khusus manusia).

## 9. Menjalankan analisis
Tab Pipeline: 9 tahap dengan nama ramah pengguna (Memeriksa dokumen, Mencari bukti, Membandingkan riwayat, Menyusun kronologi, Analisis akar penyebab, Verifikasi bukti, Rekomendasi tindakan, Kesesuaian SOP, Draf laporan), status, deskripsi, dan tombol jalankan. Nama internal tetap terlihat sebagai keterangan.

## 10. Membaca bukti
Halaman Bukti: filter, kutipan sumber, dokumen, versi, status verifikasi, support, rujukan hipotesis. Hash/section berada di "Detail teknis evidence". `CH-*` tidak pernah ditampilkan sebagai `EV-*`.

## 11. Kecukupan bukti
Tiga status dengan penjelasan bahasa manusia:
- **Bukti mencukupi untuk dianalisis** - ada indikator penyimpangan yang didukung bukti terukur.
- **Bukti belum mencukupi** - sistem tidak menebak; tambahkan bukti yang kurang.
- **Tidak ditemukan penyimpangan berdasarkan bukti yang tersedia** - bukan jaminan di luar cakupan data.

## 12. Timeline
Halaman Timeline: waktu, entity, parameter, nilai, unit, sumber, evidence, konflik. Nilai yang tidak ada ditulis "tidak tersedia".

## 13. RCA
Hipotesis kandidat dengan evidence pendukung/bertentangan, asumsi, informasi yang kurang. Kemiripan historis bukan bukti kausalitas. Keyakinan bukan bukti.

## 14. CAPA
Dikelompokkan containment/corrective/preventive; semua `PROPOSED` sampai proses approval CAPA resmi. Approval investigasi tidak otomatis menyetujui CAPA.

## 15. Hasil SOP
Halaman Konsistensi SOP: referensi SOP, bagian, potensi konflik, aksi diperiksa. Advisory, bukan sertifikasi kepatuhan.

## 16. Laporan
Halaman Laporan: draf Markdown berwatermark `DRAFT - REQUIRES HUMAN REVIEW`, dengan summary, timeline, RCA, CAPA, verifikasi, keterbatasan. Ekspor PDF/DOCX belum tersedia.

## 17. Human review
Halaman Quality Review: antrian, ringkasan gate/konflik/CAPA/laporan, ajukan review, lalu approve/reject (hanya `human_review`) atau close (hanya `approved`). Semua aksi lewat API.

## 18. Approval
AI/system → **403**. Hanya `qa_approver` manusia. UI memperbarui status dari backend.

## 19. Audit
Halaman Audit (izin `view_audit_log`): actor, role, aksi, target, waktu, previous/event hash, verifikasi rantai. Detail teknis di expander.

## 20. Persistensi data
Pilot mode menyimpan data di direktori persisten; data bertahan setelah restart dashboard maupun API. Demo mode terisolasi dan dapat di-reset dengan konfirmasi eksplisit.

## 21. Backup dan recovery
Gunakan SQLite backup API; validasi integritas, foreign key, tabel wajib, dan audit chain sebelum restore. Restore hanya ke lokasi baru, tidak pernah ke production.

## 22. Troubleshooting
Lihat `docs/TROUBLESHOOTING.md`.

## 23. Keterbatasan
OIDC belum, external signed checkpoint belum, concurrency penuh belum, P95/P99 penuh belum, grounding recall belum diukur, semantic skala besar parsial, evaluasi usability manusia belum, independent validation belum. Admin database dengan akses penuh masih dapat menulis ulang rantai lokal (accepted limitation). Tidak ada jaminan bebas bug.

## 24. Demo vs Operational
Demo Center adalah lingkungan latihan/contoh; aplikasi operasional tidak bergantung padanya. Alur normal (buat investigasi, upload, analisis, review, approve, audit) tersedia di semua mode.
