# Administrator Guide
- Akun lokal: `scripts\create_local_user.py --username ... --role ...` (password interaktif/env; menolak production path tanpa izin).
- OIDC identity: `scripts\link_external_identity.py`.
- Role/RBAC: `src/pharmaguard/governance/permissions.py`.
- Konfigurasi: environment `PHARMAGUARD_*` (tanpa secret di source).
- Log: `%LOCALAPPDATA%\Temp\opencode\pharmaguard_demo_logs`.
- Storage: SQLite + filesystem; Demo/Pilot terpisah.
- Kesehatan: `/health`, `/api/v1/meta`; `scripts\check_pharmaguard_demo.ps1`.
- Backup/restore: lihat `backup_restore_procedure.md`.
- Troubleshooting: `docs/TROUBLESHOOTING.md`.
