# Installation Guide
1. Prasyarat: Windows, Python 3.14, Node 20+, PowerShell.
2. `cd D:\pharmaguard-ai; python -m venv .venv`
3. `.venv\Scripts\python.exe -m pip install -e . pymupdf uvicorn faiss-cpu numpy pytest python-docx fastapi streamlit`
4. Frontend: `cd frontend-web; npm install; npm run build`
5. Konfigurasi: salin `.env.example` -> `.env` bila perlu; untuk pilot set `PHARMAGUARD_AUTH_MODE=token` + secret.
6. Jalankan: `powershell -ExecutionPolicy Bypass -File scripts\run_pharmaguard_demo.ps1` (atau `-Mode pilot`).
7. Buka `http://127.0.0.1:8000/app`. API docs: `/docs`.
8. Verifikasi: `scripts\check_pharmaguard_demo.ps1`.
9. Hentikan: `scripts\run_pharmaguard_demo.ps1 -Stop`.
Catatan: port 8000 bisa dipakai aplikasi lain - launcher akan berhenti dengan pesan jelas, bukan membunuh proses.
