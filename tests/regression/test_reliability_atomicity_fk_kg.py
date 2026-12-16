"""Milestone A regressions: atomic audit, foreign keys, Knowledge Graph init."""
from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from pharmaguard.domain.enums import ActorType, InvestigationStatus
from pharmaguard.domain.models.audit import AuditEvent
from pharmaguard.domain.models.document import DocumentVersion, Document
from pharmaguard.domain.enums import DocumentStatus, DocumentType
from pharmaguard.domain.ids import new_id, sha256_of
from pharmaguard.domain.models.investigation import Investigation
from pharmaguard.storage.sqlite import (
    ORMDocumentVersion,
    ORMInvestigation,
    engine,
    get_investigation,
    init_db,
    save_document,
    save_investigation,
    session_scope,
    append_audit_event,
)


def _audit(inv_id: str, action="x") -> AuditEvent:
    return AuditEvent(
        event_id=new_id("EVT"), actor_id="tester", actor_type=ActorType.AGENT,
        action=action, entity_type="investigation", entity_id=inv_id, event_type="updated",
    )


def test_business_and_audit_are_atomic():
    init_db()
    inv = Investigation(investigation_id=new_id("INV"), title="t", description="d",
                        status=InvestigationStatus.CREATED)
    with pytest.raises(RuntimeError, match="force"):
        with session_scope() as s:
            save_investigation(s, inv)
            append_audit_event(s, _audit(inv.investigation_id))
            raise RuntimeError("force rollback before commit")
    with session_scope() as s:
        assert get_investigation(s, inv.investigation_id) is None
        n = s.execute(text("SELECT COUNT(*) FROM audit_events WHERE entity_id=:e"),
                      {"e": inv.investigation_id}).scalar()
        assert n == 0


def test_audit_failure_rolls_back_business(monkeypatch):
    init_db()
    inv = Investigation(investigation_id=new_id("INV"), title="t", description="d")
    import pharmaguard.storage.sqlite as sql

    def boom(*a, **k):
        raise RuntimeError("audit insert failed")

    monkeypatch.setattr(sql, "append_audit_event", boom)
    with pytest.raises(RuntimeError, match="audit insert failed"):
        with session_scope() as s:
            save_investigation(s, inv)
            sql.append_audit_event(s, _audit(inv.investigation_id))
    with session_scope() as s:
        assert s.execute(text("SELECT COUNT(*) FROM investigations WHERE investigation_id=:e"),
                         {"e": inv.investigation_id}).scalar() == 0


def test_foreign_keys_active_on_every_connection():
    init_db()
    conns = [engine.connect(), engine.connect()]
    try:
        for c in conns:
            assert int(c.execute(text("PRAGMA foreign_keys")).scalar() or 0) == 1
    finally:
        for c in conns:
            c.close()


def test_invalid_child_foreign_key_rejected():
    init_db()
    with pytest.raises(IntegrityError):
        with session_scope() as s:
            s.add(ORMDocumentVersion(
                document_id="DOC-DOES-NOT-EXIST", version="v1.0",
                status="draft", title="x", doc_type="other",
                source_path="x", storage_path="x", sha256=sha256_of("x"), byte_size=1,
            ))
            s.flush()


def test_foreign_key_check_clean_on_temp_db():
    init_db()
    with session_scope() as s:
        rows = s.execute(text("PRAGMA foreign_key_check")).fetchall()
        assert rows == []


def test_knowledge_graph_tables_created_and_idempotent():
    init_db()
    init_db()  # second startup must not drop data or fail
    with session_scope() as s:
        tables = {r[0] for r in s.execute(text("SELECT name FROM sqlite_master WHERE type='table'")).fetchall()}
        assert "kg_nodes" in tables and "kg_edges" in tables


def test_knowledge_graph_read_write_and_provenance():
    init_db()
    from pharmaguard.knowledge_graph.storage import ORMGraphEdge, ORMGraphNode
    n1, n2, e1 = new_id("KGN"), new_id("KGN"), new_id("KGE")
    with session_scope() as s:
        s.add(ORMGraphNode(node_id=n1, entity_type="deviation", investigation_id="INV-1",
                           attributes="{}", provenance_evidence_ids="[]", created_at=1))
        s.add(ORMGraphNode(node_id=n2, entity_type="evidence", investigation_id="INV-1",
                           attributes="{}", provenance_evidence_ids="[]", created_at=1))
        s.flush()
        s.add(ORMGraphEdge(edge_id=e1, source_node_id=n1, target_node_id=n2,
                           relation="HAS_EVIDENCE", source_type="deviation", target_type="evidence",
                           investigation_id="INV-1", attributes="{}",
                           provenance_evidence_ids='["EV-1"]', created_at=1))
        s.flush()
        assert s.get(ORMGraphNode, n1) is not None
        edge = s.get(ORMGraphEdge, e1)
        assert edge.target_node_id == n2 and "EV-1" in edge.provenance_evidence_ids
    # clean up so shared temp DB is not polluted for other KG tests
    with session_scope() as s:
        s.execute(text("DELETE FROM kg_edges"))
        s.execute(text("DELETE FROM kg_nodes"))
