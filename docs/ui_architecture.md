# Arsitektur UI PharmaGuard

## Status
- **Frontend utama:** React + TypeScript + Vite (`frontend-web/`), disajikan FastAPI di `/app`.
- **Streamlit (`frontend/app.py`):** LEGACY. Tidak lagi dinyalakan launcher dan bukan UI utama.
- **Backend:** FastAPI (`src/pharmaguard`).

## Lapisan
```
Browser (React SPA, /app)
  -> ApiClient typed (fetch, actor/token header)
  -> FastAPI (/investigments, /documents, /evidence, /api/v1/meta)
  -> PolicyEngine + resource ownership
  -> Orchestration -> Agents -> Verification -> Storage (SQLite)
  -> JSON response -> TanStack Query cache -> UI
```

## Struktur frontend
```
frontend-web/src/
  app/            providers.tsx (QueryClient, Auth), router.tsx
  components/
    layout/       AppShell (sidebar, topbar, env banner, pilot gate)
    ui/           button, badge, tabs, primitives (card, input, alert, table...)
  features/
    dashboard/ investigations/ documents/ demo-center/ reviews/ audit/
    settings/ help/ NotFoundPage
  hooks/          queries.ts (TanStack Query)
  lib/
    api/          client.ts (fetch + error mapping), endpoints.ts, types.ts
    auth/         AuthProvider (demo identity / token)
    constants/    labels (status, gate, pipeline)
    utils.ts
  styles/         index.css (Tailwind v4 tokens)
  tests/          vitest + React Testing Library
```

## Rute
| Path | Halaman |
|---|---|
| `/` | Ringkasan |
| `/investigations` | Daftar investigasi |
| `/investigations/new` | Wizard investigasi |
| `/investigations/:id` | Workspace investigasi (10 tab) |
| `/documents` | Dokumen |
| `/demo` | Demo Center (4 skenario) |
| `/review` | Quality Review |
| `/audit` | Audit Trail |
| `/help` | Help Center |
| `/settings` | Pengaturan |
| `*` | Not Found |

## Integrasi API
- Meta: `/api/v1/meta` (mode demo/pilot, environment, data dir).
- Identitas demo: header `X-Actor-Id`/`X-Actor-Role` (mode demo, jelas disimulasikan).
- Mode pilot: Bearer token divalidasi server; tanpa token UI menampilkan gate "autentikasi pilot belum dikonfigurasi" (tidak memakai identitas demo diam-diam).
- Semua mutasi lewat API; tidak ada akses database langsung dari frontend.
- Error 401/403/404/409/422/500 dipetakan ke pesan bahasa manusia.

## Environment banner
Menampilkan mode demo/pilot, path database, indikator koneksi production, dan klasifikasi data. Production terdeteksi → banner merah dan operasi tulis diblokir.

## Startup
`scripts/run_pharmaguard_demo.ps1 [-Mode demo|pilot] [-Build]`:
memeriksa port, membangun frontend bila perlu, menyiapkan DB per mode, menyalakan API, menunggu health check, menyimpan PID.
`-Stop` menghentikan hanya proses PharmaGuard yang terverifikasi.

## Pengujian
- Frontend: `npm run typecheck`, `npm test` (Vitest + RTL), `npm run build`.
- Backend: `test_react_serving.py`, `test_ui_views_api.py`, AppTest suites (legacy) untuk kontrak API.
- Browser E2E (Playwright): **belum diimplementasikan** (lihat release checklist).

## Keterbatasan
- Evaluasi usability manusia belum.
- Pilot login belum tersedia.
- Playwright E2E belum.
- Screenshot visual acceptance belum dinilai manusia.
