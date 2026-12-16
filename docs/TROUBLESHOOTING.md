# Troubleshooting

| Gejala | Penyebab umum | Solusi |
|---|---|---|
| Port 8000 dipakai | Proses lain atau demo lama | Launcher menampilkan PID pemilik; hentikan sendiri atau `run_pharmaguard_demo.ps1 -Stop`. Script tidak membunuh proses lain. |
| Frontend kosong / 503 | React belum dibangun | `cd frontend-web; npm install; npm run build` atau launcher `-Build`. |
| ImportError/ModuleNotFound | Dependency venv belum lengkap | `check_pharmaguard_demo.ps1`, lalu `pip install -e . pymupdf uvicorn faiss-cpu numpy pytest python-docx fastapi`. |
| Dashboard merah "API DISCONNECTED" | API tidak berjalan | Jalankan launcher; cek `http://127.0.0.1:8000/health`. |
| Dashboard tidak terbuka | API belum siap / build hilang | Cek `http://127.0.0.1:8000/health`; cek log di `%LOCALAPPDATA%\Temp\opencode\pharmaguard_demo_logs`. |
| `ModuleNotFoundError` | Dependency belum terpasang | `scripts\check_pharmaguard_demo.ps1`, lalu `pip install -e . pymupdf uvicorn faiss-cpu numpy pytest python-docx fastapi streamlit` |
| `Invalid token` / 401 | Mode token aktif dan token salah/expired | Gunakan header/token yang benar; pada demo legacy tidak perlu token. |
| `403` saat approve | Role bukan `qa_approver` atau AI/system | Ini perilaku benar. Ganti identitas demo ke approver manusia. |
| Upload gagal | Ekstensi tidak didukung atau >50 MB | Gunakan PDF/DOCX/CSV/TXT di bawah batas. |
| Retrieval kosong | Dokumen belum terkait atau belum di-index | Pastikan dokumen dikaitkan ke investigasi dan tahap Retrieval dijalankan. |
| Evidence tidak resolve | `CH-*` dipakai sebagai `EV-*` atau evidence dari investigasi lain | Gunakan `EV-*` milik investigasi aktif. |
| Tahap pipeline gagal / 409 | Prasyarat tahap belum dijalankan | Jalankan tahap berurutan; lihat status pipeline. |
| Gate `INSUFFICIENT_EVIDENCE` | Bukti kurang/konflik/monitoring parsial | Lengkapi bukti; ini perilaku benar, bukan error. |
| Database demo rusak | File korup/skema lama | Hentikan demo lalu `reset_pharmaguard_demo.ps1 -Confirm` (backup otomatis). |
| Ingin mengulang demo | Data lama | Reset dengan konfirmasi, lalu jalankan Demo Center lagi. |
| Lupa menghentikan server | Proses background | `scripts\stop_pharmaguard_demo.ps1` (hanya proses PharmaGuard terverifikasi). |

Jika masalah berlanjut, simpan log dari `%LOCALAPPDATA%\Temp\opencode\pharmaguard_demo_logs` dan sertakan pesan error (tanpa token/kredensial).
