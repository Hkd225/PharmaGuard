# 4. Architecture and Data Flow

```
React SPA (/app) -> ApiClient -> FastAPI
  -> PolicyEngine (RBAC + resource ownership)
  -> Orchestration (lifecycle state machine, 9 stages)
  -> 7 deterministic agents (+ sufficiency/conflict/coverage)
  -> Verification engine
  -> Storage (SQLite) + filesystem documents
  -> Audit hash chain -> report generation -> PDF/DOCX export
```

| Component | Status | Detail |
|---|---|---|
| React frontend | IMPLEMENTED | `frontend-web/` (Vite, TS, Tailwind, React Router, TanStack Query) |
| FastAPI backend | IMPLEMENTED | `src/pharmaguard/main.py`, routers di `api/` |
| Database | IMPLEMENTED | SQLite via SQLAlchemy (`storage/sqlite.py`); FK aktif per koneksi |
| File storage | IMPLEMENTED | dokumen asli di data dir (filesystem) |
| Authentication | PARTIALLY IMPLEMENTED | token HS256 + akun lokal; OIDC BFF diuji dengan IdP lokal saja |
| Authorization | IMPLEMENTED | RBAC + `require_resource_access` |
| Evidence lineage | IMPLEMENTED | chunk -> EV-* dengan source hash; ownership diuji |
| Pipeline | IMPLEMENTED | 9 tahap deterministik |
| LLM integration | PARTIALLY IMPLEMENTED | Hanya Shadow Mode; tidak mengubah keputusan |
| Report generation | IMPLEMENTED | Markdown tersimpan; PDF/DOCX dari data tersimpan |
| Audit chain | IMPLEMENTED | Hash chain lokal; external checkpoint NOT CONFIGURED |
| Backup/restore | IMPLEMENTED | `storage/backup.py`, divalidasi |
| External OIDC | NOT CONFIGURED | Tenant/kredensial tidak tersedia |
| AWS KMS/S3 | NOT CONFIGURED | Akun tidak tersedia |

**Trust boundary:** rantai audit lokal tamper-evident, tetapi administrator database dengan akses penuh dapat menulis ulang seluruh rantai kecuali ada anchor eksternal independen (belum ada). Checkpoint lokal **bukan** external immutable storage.

Data flow investigasi: upload -> documents/versions/chunks -> evidence -> timeline -> hypotheses -> CAPA -> report -> export; semua keputusan mutasi melewati PolicyEngine dan tercatat di audit.
