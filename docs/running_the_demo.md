# Menjalankan Demo PharmaGuard

Semua perintah dari `D:\pharmaguard-ai`. Menggunakan **temporary database** dan data sintetis; database produksi `data/` tidak dipakai.

## Otomatis (PowerShell)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_pharmaguard_demo.ps1
```

Script akan:
- memakai `.venv\Scripts\python.exe` (atau `python` bila venv tidak ada),
- berhenti dengan pesan jelas bila port 8000/8501 sudah dipakai (tidak membunuh proses lain),
- membuat folder temporary data dan log di `%LOCALAPPDATA%\Temp\opencode\`,
- menyalakan API di `127.0.0.1:8000` dan dashboard di `127.0.0.1:8501`,
- menyimpan PID di `%LOCALAPPDATA%\Temp\opencode\pharmaguard_demo_logs\demo_pids.json`.

Hentikan demo (hanya proses yang diluncurkan script, dengan verifikasi command line):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_pharmaguard_demo.ps1 -Stop
```

## Manual

```powershell
$env:PYTHONPATH = "D:\pharmaguard-ai\src"
$env:PHARMAGUARD_DATA_DIR = "$env:LOCALAPPDATA\Temp\opencode\pharmaguard_manual"
$env:PHARMAGUARD_LLM_BASE_URL = "http://127.0.0.1:1"

# Terminal 1 - API
.\.venv\Scripts\python.exe -m uvicorn pharmaguard.main:app --host 127.0.0.1 --port 8000

# Terminal 2 - Dashboard
.\.venv\Scripts\python.exe -m streamlit run frontend\app.py --server.port 8501
```

Buka `http://127.0.0.1:8501` (dashboard) dan `http://127.0.0.1:8000/docs` (API docs).

## Instalasi dependency

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e . pymupdf uvicorn faiss-cpu numpy pytest python-docx fastapi streamlit
```

## Pengujian

```powershell
$env:PYTHONPATH = "D:\pharmaguard-ai\src"
.\.venv\Scripts\python.exe -m pytest tests -q
```

## Berkas konfigurasi

Salin `.env.example` menjadi `.env` bila perlu mengubah konfigurasi. **Jangan** commit `.env` berisi rahasia. Token Hermes dibaca dari `%LOCALAPPDATA%\hermes\auth.json` dan tidak pernah ditampilkan.
