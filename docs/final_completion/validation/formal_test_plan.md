# 6. Formal Test Plan

## Tujuan
Mendefinisikan cara verifikasi requirement dan perilaku produk secara objektif pada lingkungan lokal yang didukung.

## Scope
Auth, investigasi, dokumen, evidence/ownership, konflik, pairing, timeline, RCA, CAPA, SOP, review manusia, audit, laporan Markdown/PDF/DOCX, backup/restore.

## Exclusions
Multi-tenant cloud, PostgreSQL, IdP eksternal nyata, AWS nyata, usability manusia, validasi independen (external activities).

## Environment
Windows, Python 3.14 (`.venv`), `PYTHONPATH=src`, `PHARMAGUARD_LLM_BASE_URL=http://127.0.0.1:1`, Node 24 untuk frontend.

## Database isolation
Semua test write memakai temporary DB; `PRAGMA database_list` diuji; production/demo/pilot tidak digunakan.

## Test data
Dokumen sintetis (SOP, deviation report, log) dan korpus publik resmi untuk evaluasi eksternal.

## Preconditions
Environment terpasang; port PharmaGuard bebas (bukan 8000 milik aplikasi lain).

## Prosedur & expected output
- Backend: `.venv\Scripts\python.exe -m pytest <path> -q` -> exit 0, sesuai jumlah test.
- Frontend: `npm run typecheck`, `npm test`, `npm run build`, Playwright.
- Export: `tests/regression/test_report_export.py` -> 6 passed.
- Backup: `tests/regression/test_backup_recovery.py` -> 10 passed.

## Acceptance criteria
0 failed; tidak ada skip tidak disetujui; artefak diperiksa (bukan hanya HTTP 200).

## Evidence capture
Log pytest, JSON artefak, PDF/DOCX yang diparse, screenshot Playwright.

## Defect classification
CRITICAL/HIGH/MEDIUM/LOW sesuai dampak evidence, keamanan, persistence, workflow.

## Execution rules
Satu full suite pada satu waktu; tidak mengubah assertion agar lulus; tidak memakai mock untuk mengklaim integrasi nyata.

## Test groups
| Group | Status perencanaan |
|---|---|
| Authentication | Executed (local) |
| Investigation | Executed |
| Document association | Executed |
| Evidence ownership | Executed |
| Conflict resolution | Executed |
| Measurement pairing | Executed |
| Timeline | Executed |
| RCA/CAPA/SOP | Executed |
| Human approval | Executed |
| Audit integrity | Executed |
| Markdown report | Executed |
| PDF export | Executed |
| DOCX export | Executed |
| Backup/restore | Executed |
| Browser download E2E | NOT PERFORMED |
| External OIDC/AWS | BLOCKED |

Rencana ini tidak memberikan status PASS; hasil ada di formal_test_results.md.
