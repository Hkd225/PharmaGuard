# Upgrade and Rollback Procedure
1. Backup database dan data dir sebelum upgrade.
2. Catat versi (`/api/v1/meta`) dan dependency (`pip freeze`).
3. Pull/copy source baru (tanpa menimpa data).
4. Install dependency: `pip install -e .`
5. Build frontend: `cd frontend-web; npm install; npm run build`
6. Start; verify `/health`, `/api/v1/meta`, login, satu investigasi lama.
7. Migrasi schemas berjalan idempotent saat startup (additive). Verifikasi `PRAGMA integrity_check`.
Rollback: stop, restore source versi lama + database dari backup, rebuild frontend, start, verifikasi.
Jangan rollback dengan menghapus data.
