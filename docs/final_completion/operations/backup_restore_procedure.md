# Backup and Restore Procedure
1. Identifikasi path DB yang aktif (`/api/v1/meta` atau `PRAGMA database_list`).
2. Backup: gunakan `sqlite3.Connection.backup()` ke file baru (contoh di `tests/regression/test_backup_recovery.py`).
3. Validasi: `validate_backup(path)` - integrity_check, foreign_key_check, tabel wajib, audit chain.
4. Restore: `restore_to(backup, target_baru)` - menolak production path, menolak target yang sudah ada, menghapus target parsial bila validasi gagal.
5. Verifikasi: buka target, cek investigasi, evidence, audit.
6. Jangan menimpa source atau database produksi.
Sudah diuji: 10 test backup/restore (termasuk backup terpotong, file invalid, target production, restore terinterupsi).
