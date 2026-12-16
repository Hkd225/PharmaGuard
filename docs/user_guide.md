# Panduan Pengguna PharmaGuard AI

PharmaGuard AI adalah asisten investigasi penyimpangan GMP untuk tim Quality. Ia membantu mengumpulkan bukti, menyusun kronologi, mengusulkan hipotesis akar penyebab dan CAPA, serta menulis draf laporan. **Keputusan tetap milik manusia.**

> Prototipe PoC dengan data sintetis. **Bukan production-ready dan bukan GMP-compliant.** AI tidak pernah menyetujui apa pun.

## Memulai
Jalankan `scripts\run_pharmaguard_demo.ps1` lalu buka `http://127.0.0.1:8000/app`.

Navigasi React dikelompokkan: Ruang Kerja (Ringkasan, Investigasi, Dokumen), Quality (Review, Audit), Pembelajaran (Demo Center, Help Center), Sistem (Pengaturan). Kapabilitas yang sama dengan panduan di bawah tersedia sebagai tab di dalam workspace investigasi.

Banner kuning menandakan: `SYNTHETIC DEMO ENVIRONMENT - TEMPORARY DATABASE - NOT PRODUCTION`. Jika banner merah "PRODUCTION DATABASE TERDETEKSI", operasi tulis diblokir.

## Masuk mode pilot
Mode pilot memerlukan akun lokal (`POST /auth/login`). Buat akun via
`scripts\create_local_user.py`, lalu masuk di dashboard. Password disimpan sebagai
hash scrypt; role berasal dari database, bukan dari header klien. Token berlaku
sesuai TTL dan disimpan hanya di sesi. Detail: `docs/pilot_authentication.md`.

## Identitas demo (sidebar)
Pilih **Role** dan **Actor ID**. Ini hanya identitas demo untuk mode `legacy`; backend tetap menjadi otoritas (RBAC, ownership, human-only approval). Pada mode `token`, header identitas klien diabaikan.

## Halaman

### Demo Center
Preset skenario sintetis:
- **DEMO-01** bukti cukup dengan penyimpangan → `SUFFICIENT_EVIDENCE`.
- **DEMO-02** bukti tidak cukup → `INSUFFICIENT_EVIDENCE`.
- **DEMO-03** operasi normal → `NO_DEVIATION_DETECTED`.
- **DEMO-04** bukti bertentangan → `INSUFFICIENT_EVIDENCE`.

Toggle "Jalankan seluruh 9 tahap" (default aktif) membuat investigasi dan menjalankan pipeline. Hasil gate aktual ditampilkan dan dibandingkan dengan ekspektasi scenario; perbedaan dicatat, tidak diubah.

### Ringkasan
Metrik workspace (aktif, menunggu review, belum selesai, perlu informasi, dokumen) dan daftar investigasi. Pilih "Buka investigasi ini" untuk menjadikannya aktif.

### Investigasi
- Form pembuatan investigasi: judul, deskripsi deviasi, prioritas, dokumen, batch, equipment, konfirmasi. ID dibuat server (`INV-...`).
- Pipeline 9 tahap dengan status nyata: `COMPLETED`, `READY`, `FAILED`, `NOT RUN`. Tombol per tahap, "tahap berikutnya", atau "semua tahap tersisa".
- Tab: Gate & Konflik, Evidence Sufficiency, Retrieval & Provenance, Evidence Explorer, SOP Consistency.

### Dokumen
Upload PDF/DOCX/CSV/TXT (maks 50 MB). Alur `Uploaded -> Processed -> Indexed`; jumlah chunk/index tidak diekspos API. Daftar dokumen. Approval versi SOP hanya oleh manusia.

### Bukti
Filter dan pencarian evidence. Setiap kartu: ID, dokumen, versi, kutipan, hash, status verifikasi, support, dan rujukan hipotesis. `CH-*` tidak pernah ditampilkan sebagai `EV-*`.

### Timeline
Event tersortir: waktu, entity, parameter, nilai, unit, sumber, evidence, konflik. Field yang tidak tersedia ditulis "tidak tersedia".

### RCA
Gate sufficiency, hipotesis kandidat, evidence pendukung/bertentangan, asumsi, missing information. Hipotesis historis ditandai "kemiripan bukan kausalitas".

### CAPA
Dikelompokkan containment/corrective/preventive. Semua `PROPOSED` sampai disetujui lewat workflow. Tidak dibuat bila gate tidak `SUFFICIENT_EVIDENCE`.

### Konsistensi SOP
Status advisory (`CONSISTENT`/`POTENTIAL_CONFLICT`/`INSUFFICIENT_INFORMATION`), referensi SOP, konflik. Ketiadaan konflik bukan bukti kepatuhan penuh.

### Laporan
Draf berwatermark `DRAFT - REQUIRES HUMAN REVIEW`.

### Quality Review
Antrian review, ringkasan gate/konflik/CAPA/laporan, tombol submit-review, approve/reject/close (human-only). Semua tombol memanggil API; error (mis. 403) ditampilkan apa adanya.

### Audit
Butuh izin `view_audit_log` (reviewer/approver/auditor/admin). Menampilkan actor, role, aksi, target, waktu, `previous_hash`, `event_hash`, dan status verifikasi rantai.

### Retrieval & Evaluasi
Provenance retrieval, konflik material, coverage assessment, dan cara menjalankan benchmark beku dari CLI (ground truth tidak diubah).

### LLM Shadow
Output eksperimental Hermes Shadow. **Bukan hasil investigasi resmi**; tidak mengubah status/RCA/CAPA/approval/audit.

### Pengaturan
Status API, environment, path database, indikator production, identitas, dan dokumentasi.

## Membaca status
- Hijau = berhasil/tervalidasi · Kuning = perlu perhatian/pending · Merah = gagal/ditolak · Abu-abu = belum/tidak tersedia · Biru = informasi.
- `PROPOSED` ≠ disetujui · `CANDIDATE` ≠ fakta · `DRAFT` ≠ final · `PARTIAL PASS` ≠ PASS.

## Batas penggunaan
Lihat `pharmaguard_prototype_freeze/INTENDED_USE_AND_LIMITATIONS.md`. Tidak untuk keputusan batch, approval deviasi/CAPA, atau otorisasi produksi.
