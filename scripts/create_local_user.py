"""Create or update a local account for pilot authentication.

Password is read interactively (never from argv, so it does not appear in the
process list or shell history). Refuses to write to the production database
unless --allow-production is given explicitly.

Usage:
    python scripts/create_local_user.py --username qa.approver --role qa_approver
    python scripts/create_local_user.py --username qa.approver --role qa_approver --disable
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pharmaguard.api.auth import hash_password  # noqa: E402
from pharmaguard.domain.enums import RoleName  # noqa: E402
from pharmaguard.domain.settings import get_settings  # noqa: E402
from pharmaguard.storage.sqlite import init_db, session_scope, upsert_local_user  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Create/update a PharmaGuard local account")
    parser.add_argument("--username", required=True)
    parser.add_argument("--role", required=True, choices=[r.value for r in RoleName])
    parser.add_argument("--disable", action="store_true")
    parser.add_argument("--allow-production", action="store_true")
    parser.add_argument("--password-env", default=None,
                        help="Read the password from this environment variable (automation)")
    args = parser.parse_args()

    settings = get_settings()
    db_path = str(settings.sqlite_path)
    normalized = db_path.replace("\\", "/").lower()
    print(f"Database target: {db_path}")
    if "pharmaguard-ai/data" in normalized and not args.allow_production:
        print("MENOLAK: path menunjuk database production. Gunakan PHARMAGUARD_DATA_DIR "
              "(demo/pilot) atau tambahkan --allow-production secara sadar.")
        return 2

    if args.disable:
        password_hash = "disabled"
        print("Akun akan dinonaktifkan (password tidak dipakai).")
    elif args.password_env:
        password = os.environ.get(args.password_env, "")
        if len(password) < 10:
            print(f"Environment {args.password_env} tidak berisi password (min 10 karakter).")
            return 1
        password_hash = hash_password(password)
    else:
        password = getpass.getpass("Password: ")
        confirm = getpass.getpass("Ulangi password: ")
        if password != confirm:
            print("Password tidak sama.")
            return 1
        if len(password) < 10:
            print("Password minimal 10 karakter.")
            return 1
        password_hash = hash_password(password)

    init_db()
    with session_scope() as session:
        upsert_local_user(session, args.username, password_hash, args.role, disabled=args.disable)
    print(f"Akun '{args.username}' role '{args.role}' "
          f"{'dinonaktifkan' if args.disable else 'disimpan'}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
