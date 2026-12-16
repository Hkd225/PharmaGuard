"""Backup validation and safe restore for the SQLite store.

A restore is only allowed into a NEW target after the backup passes:
  - SQLite integrity_check,
  - foreign_key_check,
  - required-table check,
  - audit hash-chain verification (when the chain is fully hashed).

The production database is never a valid target, and the source file is never
modified. SQLite's online backup API is used instead of copying files.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List

PRODUCTION_DB = Path(__file__).resolve().parents[3] / "data" / "pharmaguard.db"

REQUIRED_TABLES = {
    "investigations", "audit_events", "evidence", "documents",
    "document_versions", "document_chunks", "timeline_events",
    "root_cause_hypotheses", "capa_recommendations", "investigation_reports",
    "human_reviews",
}


def _connect_ro(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)


def validate_backup(path: Path) -> Dict[str, Any]:
    """Inspect a backup without modifying it. Returns a report dict."""
    path = Path(path)
    report: Dict[str, Any] = {
        "path": str(path), "exists": path.is_file(), "valid": False,
        "integrity_check": None, "foreign_key_violations": None,
        "missing_tables": sorted(REQUIRED_TABLES), "audit_chain": None,
        "legacy_audit_rows": None, "errors": [],
    }
    if not path.is_file():
        report["errors"].append("file does not exist")
        return report
    if path.stat().st_size == 0:
        report["errors"].append("empty file")
        return report
    try:
        conn = _connect_ro(path)
    except sqlite3.Error as exc:
        report["errors"].append(f"cannot open: {exc}")
        return report
    try:
        header = path.read_bytes()[:16]
        if not header.startswith(b"SQLite format 3\x00"):
            report["errors"].append("invalid SQLite header")
            return report
        integrity = conn.execute("PRAGMA integrity_check").fetchone()
        report["integrity_check"] = integrity[0] if integrity else None
        if report["integrity_check"] != "ok":
            report["errors"].append("integrity_check failed")
            return report
        report["foreign_key_violations"] = len(conn.execute("PRAGMA foreign_key_check").fetchall())
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        report["missing_tables"] = sorted(REQUIRED_TABLES - tables)
        if report["missing_tables"]:
            report["errors"].append("missing required tables")
            return report
        # Audit hash-chain verification (read-only).
        rows = conn.execute(
            "SELECT event_id,timestamp,actor_id,actor_type,actor_role,action,entity_type,"
            "entity_id,event_type,previous_state,new_state,details,output_hash,"
            "previous_hash,event_hash FROM audit_events ORDER BY rowid"
        ).fetchall()
        import json as _json
        events = [{
            "event_id": r[0], "timestamp": r[1], "actor_id": r[2], "actor_type": r[3],
            "actor_role": r[4], "action": r[5], "entity_type": r[6], "entity_id": r[7],
            "event_type": r[8], "previous_state": r[9], "new_state": r[10],
            "details": _json.loads(r[11] or "{}"), "output_hash": r[12],
            "previous_hash": r[13], "event_hash": r[14],
        } for r in rows]
        legacy = [e for e in events if not e["event_hash"]]
        report["legacy_audit_rows"] = len(legacy)
        if legacy:
            report["audit_chain"] = "legacy_rows_unverifiable"
        else:
            from pharmaguard.governance.audit_chain import verify_chain
            ok, issues = verify_chain(events)
            report["audit_chain"] = "valid" if ok else "invalid"
            if not ok:
                report["errors"].append("audit chain invalid: " + "; ".join(issues[:3]))
                return report
        report["valid"] = True
        return report
    except sqlite3.Error as exc:
        report["errors"].append(f"sqlite error: {exc}")
        return report
    finally:
        conn.close()


def restore_to(backup: Path, target: Path) -> Dict[str, Any]:
    """Restore a validated backup into a NEW target (never production)."""
    backup, target = Path(backup), Path(target)
    if target.resolve() == PRODUCTION_DB.resolve():
        raise ValueError("refusing to restore into the production database")
    if target.exists():
        raise ValueError("target already exists; choose a new restore location")
    if backup.resolve() == target.resolve():
        raise ValueError("target must differ from source")
    report = validate_backup(backup)
    if not report["valid"]:
        raise ValueError(f"backup failed validation: {report['errors']}")
    target.parent.mkdir(parents=True, exist_ok=True)
    src = _connect_ro(backup)
    dst = sqlite3.connect(str(target))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    restored = validate_backup(target)
    if not restored["valid"]:
        # An interrupted/failed restore must not be mistaken for a usable DB.
        try:
            target.unlink()
        except OSError:
            pass
        raise ValueError(f"restored database failed validation: {restored['errors']}")
    return {"backup": report, "restored": restored, "restore_ok": True}
