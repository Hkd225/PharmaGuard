# 10. Configuration Management

| Item | Value |
|---|---|
| Python | 3.14.0 (Windows) |
| Frontend | Node 24.11.1 / npm 11.21.1; Vite 8, React 19, TypeScript 6.0.3 |
| Backend deps | `pyproject.toml` (FastAPI, SQLAlchemy, Pydantic v2, PyMuPDF, python-docx, faiss-cpu, numpy, dll.) |
| Optional extras | `oidc = pyjwt[crypto]`, `checkpoint = cryptography`, `dev = ...` |
| Config | `PHARMAGUARD_*` environment (lihat `.env.example`); tidak ada secret di source |
| Mode | `PHARMAGUARD_MODE=demo|pilot`; database terpisah |
| DB paths | Demo `%LOCALAPPDATA%\PharmaGuardAI\demo\data`; Pilot `...\pilot\data`; Production `D:\pharmaguard-ai\data\pharmaguard.db` |
| Provider | LLM opsional; regression sengaja `http://127.0.0.1:1` (deterministik) |
| Secret handling | Hermes token dari auth store lokal; OIDC secret via env/file; tidak dicetak |
| Startup | `scripts/run_pharmaguard_demo.ps1 [-Mode demo|pilot]` |
| Export | PyMuPDF (PDF), python-docx (DOCX) - dependency yang sudah ada |
| Git | Bukan repository Git; tidak ada commit/tag |

Tidak ada kredensial, token, atau password hash dalam dokumen ini.
