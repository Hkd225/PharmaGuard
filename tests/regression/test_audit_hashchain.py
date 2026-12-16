"""Tamper-evident audit hash chain regression."""
from __future__ import annotations

import pytest

from pharmaguard.domain.enums import ActorType
from pharmaguard.domain.models.audit import AuditEvent
from pharmaguard.domain.ids import new_id
from pharmaguard.governance.audit_chain import verify_chain
from pharmaguard.storage.sqlite import append_audit_event, init_db, list_audit_events, session_scope
from sqlalchemy import text


def _ev(entity_id="INV-1", action="x"):
    return AuditEvent(event_id=new_id("EVT"), actor_id="tester", actor_type=ActorType.HUMAN,
                      action=action, entity_type="investigation", entity_id=entity_id, event_type="updated")


def test_chain_append_and_verify(tmp_path, monkeypatch):
    init_db()
    entity = "INV-" + new_id("INV")
    with session_scope() as s:
        append_audit_event(s, _ev(entity_id=entity, action="a"))
        append_audit_event(s, _ev(entity_id=entity, action="b"))
        append_audit_event(s, _ev(entity_id=entity, action="c"))
    with session_scope() as s:
        events = [e.model_dump(mode="json") for e in list_audit_events(s, limit=100000)]
    ok, issues = verify_chain(events)
    assert ok, issues
    mine = [e for e in events if e["entity_id"] == entity]
    assert len(mine) == 3 and mine[0]["event_hash"]
    assert mine[1]["previous_hash"] == mine[0]["event_hash"]


def test_tamper_modified_event_detected(tmp_path):
    from pharmaguard.domain.settings import get_settings
    import pharmaguard.storage.sqlite as sql
    orig_engine = sql.engine
    init_db()
    try:
        with session_scope() as s:
            append_audit_event(s, _ev(action="a"))
            append_audit_event(s, _ev(action="b"))
        with session_scope() as s:
            events = [e.model_dump(mode="json") for e in list_audit_events(s, limit=100000)]
        events[-1]["action"] = "tampered"
        ok, issues = verify_chain(events)
        assert not ok
    finally:
        sql.engine = orig_engine
