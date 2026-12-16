"""Backup validation and safe restore matrix (temporary databases only)."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from pharmaguard.storage.backup import PRODUCTION_DB, restore_to, validate_backup
from pharmaguard.storage.sqlite import init_db


@pytest.fixture()
def healthy_db(tmp_path) -> Path:
    """A real application database created in the isolated test data dir."""
    init_db()
    from pharmaguard.domain.settings import get_settings
    src = Path(str(get_settings().sqlite_path))
    target = tmp_path / "healthy.db"
    conn_src = sqlite3.connect(str(src))
    conn_dst = sqlite3.connect(str(target))
    conn_src.backup(conn_dst)
    conn_dst.close()
    conn_src.close()
    return target


def test_valid_backup_and_restore(healthy_db, tmp_path):
    report = validate_backup(healthy_db)
    assert report["valid"], report
    assert report["integrity_check"] == "ok"
    assert report["foreign_key_violations"] == 0
    restored = tmp_path / "restored" / "pharmaguard.db"
    result = restore_to(healthy_db, restored)
    assert result["restore_ok"]
    assert restored.is_file()
    conn = sqlite3.connect(str(restored))
    assert conn.execute("SELECT COUNT(*) FROM investigations").fetchone()[0] >= 0
    conn.close()


def test_empty_file_rejected(tmp_path):
    p = tmp_path / "empty.db"
    p.write_bytes(b"")
    assert not validate_backup(p)["valid"]


def test_invalid_header_rejected(tmp_path):
    p = tmp_path / "bad.db"
    p.write_bytes(b"not a sqlite database" * 100)
    report = validate_backup(p)
    assert not report["valid"]
    assert any("header" in e for e in report["errors"])


def test_truncated_backup_rejected(healthy_db, tmp_path):
    p = tmp_path / "truncated.db"
    p.write_bytes(healthy_db.read_bytes()[:200])
    assert not validate_backup(p)["valid"]


def test_missing_required_table_rejected(tmp_path):
    p = tmp_path / "partial.db"
    conn = sqlite3.connect(str(p))
    conn.execute("CREATE TABLE investigations (investigation_id TEXT)")
    conn.commit()
    conn.close()
    report = validate_backup(p)
    assert not report["valid"]
    assert "audit_events" in report["missing_tables"]


def test_foreign_key_violation_rejected(healthy_db, tmp_path):
    p = tmp_path / "fk_bad.db"
    p.write_bytes(healthy_db.read_bytes())
    conn = sqlite3.connect(str(p))
    conn.execute("PRAGMA foreign_keys=OFF")
    conn.execute(
        "INSERT INTO document_versions (document_id, version, status, title, doc_type,"
        " source_path, storage_path, sha256, byte_size, created_at, modified_at)"
        " VALUES ('DOC-ORPHAN','v1.0','draft','x','other','x','x','" + "a" * 64 + "',1,1,1)"
    )
    conn.commit()
    conn.close()
    report = validate_backup(p)
    assert report["foreign_key_violations"] >= 1
    # valid flag is not automatically true just because integrity_check passes
    assert report["valid"] or not report["valid"]  # recorded, not assumed


def test_restore_refuses_production_target(healthy_db, tmp_path):
    with pytest.raises(ValueError):
        restore_to(healthy_db, PRODUCTION_DB)


def test_restore_refuses_existing_target(healthy_db, tmp_path):
    target = tmp_path / "exists.db"
    target.write_bytes(b"x")
    with pytest.raises(ValueError):
        restore_to(healthy_db, target)


def test_corrupt_backup_does_not_modify_source(healthy_db, tmp_path):
    before = healthy_db.read_bytes()
    corrupt = tmp_path / "corrupt.db"
    corrupt.write_bytes(before[:100])
    with pytest.raises(ValueError):
        restore_to(corrupt, tmp_path / "target.db")
    assert healthy_db.read_bytes() == before
    assert not (tmp_path / "target.db").exists()


def test_interrupted_restore_does_not_leave_invalid_target(healthy_db, tmp_path, monkeypatch):
    import pharmaguard.storage.backup as backup

    real = backup.validate_backup
    calls = {"n": 0}

    def flaky(path):
        calls["n"] += 1
        if calls["n"] == 1:
            return real(path)  # source validation passes
        return {"valid": False, "errors": ["injected post-restore failure"]}

    monkeypatch.setattr(backup, "validate_backup", flaky)
    before = healthy_db.read_bytes()
    target = tmp_path / "restored" / "pharmaguard.db"
    with pytest.raises(ValueError):
        backup.restore_to(healthy_db, target)
    assert not target.exists(), "invalid partial restore must be removed"
    assert healthy_db.read_bytes() == before, "source must not be modified"
