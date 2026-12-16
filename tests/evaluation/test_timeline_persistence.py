"""TPT — permanent D4 timeline persistence regression (master §D4/§F2).

All scenarios use a temporary SQLite database. The production database is
never a write target: every connection is created from ``tmp_path`` and the
effective database path is asserted with ``PRAGMA database_list``.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

import pharmaguard.storage.sqlite as sqlite_mod
from pharmaguard.domain.enums import InvestigationStatus
from pharmaguard.domain.models import TimelineEvent
from pharmaguard.storage.sqlite import Base, ORMTimelineEvent, _ensure_timeline_columns, init_db

PRODUCTION_DB = Path("D:/pharmaguard-ai/data/pharmaguard.db").resolve()
NEW_COLUMNS = ("entity", "parameter", "value", "unit")

# Actual legacy schema = 11 columns (the four D4 columns absent).
LEGACY_DDL = """
CREATE TABLE timeline_events (
    event_id VARCHAR NOT NULL PRIMARY KEY,
    investigation_id VARCHAR NOT NULL,
    event_type VARCHAR NOT NULL,
    description VARCHAR NOT NULL,
    event_time INTEGER,
    timezone VARCHAR,
    source_ref VARCHAR,
    evidence_ids VARCHAR DEFAULT '[]' NOT NULL,
    is_conflicting BOOLEAN DEFAULT 0 NOT NULL,
    source_agent_id VARCHAR DEFAULT 'timeline_agent' NOT NULL,
    created_at INTEGER NOT NULL
)
"""
LEGACY_INSERT = """
INSERT INTO timeline_events
  (event_id, investigation_id, event_type, description, event_time, timezone,
   source_ref, evidence_ids, is_conflicting, source_agent_id, created_at)
VALUES
  (:eid, :iid, 'deviation_observed', 'Legacy observation without structured measurement',
   1782000000, 'UTC', 'CH-OLD', '[]', 0, 'timeline_agent', 1782000001)
"""


def _db_path(tmp_path: Path) -> Path:
    return (tmp_path / "tpt_timeline.db").resolve()


def _engine_for(path: Path):
    return create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})


def _columns(engine) -> dict:
    with engine.connect() as conn:
        return {row[1]: (row[2], bool(row[3])) for row in conn.execute(text("PRAGMA table_info(timeline_events)"))}


def _make_legacy_db(path: Path, rows=1):
    eng = _engine_for(path)
    with eng.begin() as conn:
        conn.execute(text(LEGACY_DDL))
        for n in range(rows):
            conn.execute(text(LEGACY_INSERT), {
                "eid": f"TEV-LEGACY-{n:03d}", "iid": "INV-LEGACY",
            })
    return eng


@pytest.fixture()
def tpt_db(tmp_path, monkeypatch):
    """Full-schema temporary DB; production engine replaced only for this test."""
    path = _db_path(tmp_path)
    eng = _engine_for(path)
    Base.metadata.create_all(bind=eng)
    monkeypatch.setattr(sqlite_mod, "engine", eng)
    yield eng, path, sessionmaker(bind=eng, expire_on_commit=False)
    eng.dispose()


def test_tpt01_schema_columns(tpt_db):
    eng, path, _ = tpt_db
    cols = _columns(eng)
    for name in NEW_COLUMNS:
        assert name in cols, f"missing column {name} on {path}"
    assert cols["entity"][0].upper().startswith("VARCHAR")
    assert cols["parameter"][0].upper().startswith("VARCHAR")
    assert cols["value"][0].upper() == "FLOAT"
    assert cols["unit"][0].upper().startswith("VARCHAR")


def test_tpt02_orm_mapping(tpt_db):
    eng, _, _ = tpt_db
    mapped = {c.name: c for c in ORMTimelineEvent.__table__.columns}
    physical = _columns(eng)
    for name in NEW_COLUMNS:
        assert name in mapped
        assert name in physical
        assert mapped[name].nullable is True
    assert str(mapped["value"].type).upper() == "FLOAT"
    assert "timeline_events" in inspect(eng).get_table_names()


def test_tpt03_insert_commit_close_reopen_read(tpt_db, tmp_path):
    eng, path, SessionA = tpt_db
    a = SessionA()
    ev = ORMTimelineEvent(
        event_id="TEV-TPT-ROUNDTRIP", investigation_id="INV-TPT",
        event_type="deviation_observed", description="Synthetic timeline persistence probe",
        event_time=1782000000, created_at=1782000001,
        entity="Mixer-01", parameter="impeller_speed", value=1450.0, unit="rpm",
    )
    a.add(ev)
    a.commit()
    a.close()
    eng.dispose()  # close/dispose the previous connection entirely

    eng2 = _engine_for(path)
    try:
        b = sessionmaker(bind=eng2, expire_on_commit=False)()
        try:
            got = b.get(ORMTimelineEvent, "TEV-TPT-ROUNDTRIP")
            assert got is not None
            assert (got.entity, got.parameter, got.value, got.unit) == (
                "Mixer-01", "impeller_speed", 1450.0, "rpm"
            )
        finally:
            b.close()
    finally:
        eng2.dispose()


def test_tpt04_legacy_record_compatibility(tmp_path, monkeypatch):
    path = _db_path(tmp_path)
    eng = _make_legacy_db(path)
    monkeypatch.setattr(sqlite_mod, "engine", eng)
    try:
        init_db()
        Session = sessionmaker(bind=eng, expire_on_commit=False)
        s = Session()
        try:
            row = s.get(ORMTimelineEvent, "TEV-LEGACY-000")
            assert row is not None
            assert row.description == "Legacy observation without structured measurement"
            assert (row.entity, row.parameter, row.value, row.unit) == (None, None, None, None)
        finally:
            s.close()
    finally:
        eng.dispose()


def test_tpt05_migration_idempotency(tmp_path, monkeypatch):
    path = _db_path(tmp_path)
    eng = _make_legacy_db(path)
    monkeypatch.setattr(sqlite_mod, "engine", eng)
    try:
        init_db()
        init_db()
        cols = _columns(eng)
        assert all(c in cols for c in NEW_COLUMNS)
        assert len(cols) == 15
        with eng.connect() as conn:
            assert conn.execute(text("SELECT COUNT(*) FROM timeline_events")).scalar_one() == 1
    finally:
        eng.dispose()


def test_tpt06_migration_failure_visibility(tmp_path, monkeypatch):
    """Fault injection is a real DB condition: the table to migrate is absent."""
    path = _db_path(tmp_path)
    eng = _make_legacy_db(path)
    with eng.begin() as conn:
        conn.execute(text("ALTER TABLE timeline_events RENAME TO timeline_events_hidden"))
    monkeypatch.setattr(sqlite_mod, "engine", eng)
    try:
        # Call the actual migration helper directly: create_all() would
        # recreate the missing table and mask the injected DB condition.
        with pytest.raises(Exception) as exc:
            _ensure_timeline_columns()
        assert "timeline_events" in str(exc.value).lower() or "D4" in str(exc.value)
        with eng.connect() as conn:
            names = {r[1] for r in conn.execute(text("PRAGMA table_info(timeline_events_hidden)"))}
            assert all(c not in names for c in NEW_COLUMNS)
    finally:
        eng.dispose()


def test_tpt07_data_preservation(tmp_path, monkeypatch):
    path = _db_path(tmp_path)
    eng = _make_legacy_db(path, rows=3)
    monkeypatch.setattr(sqlite_mod, "engine", eng)
    try:
        with eng.connect() as conn:
            before = conn.execute(text(
                "SELECT event_id, investigation_id, description, created_at "
                "FROM timeline_events ORDER BY event_id"
            )).all()
        init_db()
        with eng.connect() as conn:
            after = conn.execute(text(
                "SELECT event_id, investigation_id, description, created_at "
                "FROM timeline_events ORDER BY event_id"
            )).all()
            total = conn.execute(text("SELECT COUNT(*) FROM timeline_events")).scalar_one()
            nulls = conn.execute(text(
                "SELECT COUNT(*) FROM timeline_events WHERE entity IS NULL AND parameter IS NULL "
                "AND value IS NULL AND unit IS NULL"
            )).scalar_one()
        assert before == after and len(after) == 3 and total == 3 and nulls == 3
    finally:
        eng.dispose()


def test_tpt08_production_isolation_guard(tpt_db):
    eng, path, _ = tpt_db
    assert path == _db_path(path.parent)
    assert path != PRODUCTION_DB
    with eng.connect() as conn:
        listed = [Path(r[2]).resolve() for r in conn.execute(text("PRAGMA database_list")) if r[2]]
    assert listed and listed[0] == path
    assert PRODUCTION_DB not in listed
