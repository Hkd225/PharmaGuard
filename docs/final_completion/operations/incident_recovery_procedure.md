# Incident Recovery Procedure
| Gejala | Tindakan |
|---|---|
| API gagal start | Cek port (bukan aplikasi lain), log `api_*.log`, `check_pharmaguard_demo.ps1` |
| Database rusak | Identifikasi path, backup file, validasi backup, restore ke target baru, verifikasi |
| Storage/dokumen hilang | Cek data dir; jangan hapus; pulihkan dari backup file yang sesuai |
| Provider unavailable / 429 | Seed pipeline deterministik tetap berjalan; LLM shadow gagal aman |
| Export gagal | Cek `report_id` ada; cek log; ulangi aman; tidak ada klaim sukses palsu |
| Worker/analisis gagal | Status tahap tidak maju (fail-closed); muat ulang; jalankan ulang setelah perbaikan |
| Dashboard tidak terbuka | Cek `/health` dan build `frontend-web/dist` |
