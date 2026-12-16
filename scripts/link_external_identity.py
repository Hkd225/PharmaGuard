"""Link an external OIDC identity (issuer, subject) to an internal account.

Explicit administrator action only: no automatic linking by email.

    python scripts/link_external_identity.py --issuer <iss> --subject <sub> \
        --username qa.approver --role qa_approver
    python scripts/link_external_identity.py ... --disable
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pharmaguard.domain.enums import RoleName  # noqa: E402
from pharmaguard.domain.settings import get_settings  # noqa: E402
from pharmaguard.storage.sqlite import (  # noqa: E402
    get_external_identity,
    init_db,
    session_scope,
    upsert_external_identity,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Link an external OIDC identity")
    parser.add_argument("--issuer", required=True)
    parser.add_argument("--subject", required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--role", required=True, choices=[r.value for r in RoleName])
    parser.add_argument("--disable", action="store_true")
    parser.add_argument("--allow-production", action="store_true")
    args = parser.parse_args()

    settings = get_settings()
    db_path = str(settings.sqlite_path)
    print(f"Database target: {db_path}")
    if "pharmaguard-ai/data" in db_path.replace("\\", "/").lower() and not args.allow_production:
        print("MENOLAK: path menunjuk database production (gunakan --allow-production secara sadar).")
        return 2

    init_db()
    with session_scope() as session:
        try:
            upsert_external_identity(session, args.issuer, args.subject, args.username,
                                     args.role, disabled=args.disable)
        except ValueError as exc:
            print(f"GAGAL: {exc}")
            return 1
        record = get_external_identity(session, args.issuer, args.subject)
    print(f"Identity {args.issuer} / {args.subject} -> {record.username} "
          f"({record.role}), disabled={record.disabled}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
