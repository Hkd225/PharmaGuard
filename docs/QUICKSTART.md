# PharmaGuard AI - Quickstart

Syarat: Windows, Python 3.11+ (diuji 3.14), Node.js 20+ (untuk frontend React), PowerShell.

```powershell
cd D:\pharmaguard-ai
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e . pymupdf uvicorn faiss-cpu numpy pytest python-docx fastapi
```

Build frontend React sekali (atau gunakan `-Build` pada launcher):

```powershell
cd frontend-web
npm install
npm run build
cd ..
```

Jalankan demo (satu perintah):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_pharmaguard_demo.ps1
```

- Dashboard (React): `http://127.0.0.1:8000/app`
- API docs (administrator teknis): `http://127.0.0.1:8000/docs`
- Database demo: `%LOCALAPPDATA%\PharmaGuardAI\demo\data\pharmaguard.db` (bukan production)

Mode pilot (database persisten terpisah):

```powershell
$env:PHARMAGUARD_AUTH_MODE = "token"
$env:PHARMAGUARD_AUTH_SECRET = "<secret acak, jangan di-commit>"
$env:PHARMAGUARD_DATA_DIR = "$env:LOCALAPPDATA\PharmaGuardAI\pilot\data"
.\venv\Scripts\python.exe scripts\create_local_user.py --username qa.approver --role qa_approver
powershell -ExecutionPolicy Bypass -File scripts\run_pharmaguard_demo.ps1 -Mode pilot
```

Di mode pilot, dashboard meminta login akun lokal (password di-hash server-side,
role diambil dari database). Detail: `docs/pilot_authentication.md`.

Hentikan:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_pharmaguard_demo.ps1 -Stop
```

Reset data demo (konfirmasi eksplisit; backup otomatis dulu):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\reset_pharmaguard_demo.ps1 -Confirm
```

Cek environment:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\check_pharmaguard_demo.ps1
```

## Alur cepat
1. Buka `http://127.0.0.1:8000/app`.
2. **Demo Center** → jalankan `DEMO-01`.
3. **Investigasi** → periksa pipeline, gate, kronologi, bukti, RCA, CAPA, laporan.
4. **Quality Review** → ajukan review → ganti role ke QA Approver → setujui → tutup.
5. **Audit** (role QA Auditor) → periksa hash chain.

## Kesalahan umum
- **Port 8000 dipakai proses lain** → launcher menampilkan PID pemilik; hentikan proses itu sendiri (script tidak membunuh proses lain).
- **Frontend belum dibangun** → jalankan `npm run build` di `frontend-web` atau launcher dengan `-Build`.
- **API tidak terhubung** → dashboard menampilkan status API TERPUTUS; jalankan launcher.
- **Dependency hilang** → `check_pharmaguard_demo.ps1`.

Lihat `docs/TROUBLESHOOTING.md`.
