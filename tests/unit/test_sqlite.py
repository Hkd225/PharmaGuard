"""Storage — master §8.

All writes return domain models (no ORM leakage into other layers). Audit
events are append-only by convention.
"""

from __future__ import annotations

from sqlalchemy import inspect

from pharmaguard.domain.contracts import AgentOutput
from pharmaguard.domain.enums import ApprovalAction, ActorType, RoleName
from pharmaguard.domain.ids import new_id
from pharmaguard.domain.models import AuditEvent, HumanReview, Investigation
from pharmaguard.storage.sqlite import (
    engine,
    get_investigation,
    init_db,
    list_audit_events,
    list_human_reviews,
    list_investigations,
    list_pending_reviews,
    save_human_review,
    save_investigation,
    append_audit_event,
)


def _make_investigation(status: str = "created", title: str = "Investigation of C42 deviation") -> Investigation:
    return Investigation(
        investigation_id=new_id("INV"),
        title=title,
        description="Deviation during batch Campaign C42 — deviation report EV-001.",
        status=status,
        document_ids=["DOC-1"],
        equipment_ids=["EQ-1"],
        batch_ids=["B-42"],
        agent_outputs=[
            AgentOutput.from_agent(
                "root_cause_agent", "root_cause_hypotheses",
                {"hypotheses": [{"id": "H-1", "desc": "x"}]},
            )
        ],
    )


class TestStorage:
    def test_init_db_creates_core_tables(self, db_session):
        inspector = inspect(engine)
        for table in ("investigations", "human_reviews", "audit_events"):
            assert table in inspector.get_table_names(), f"missing table {table}"

    def test_save_and_get_investigation_roundtrip(self, db_session):
        inv = _make_investigation()
        save_investigation(db_session, inv)
        fetched = get_investigation(db_session, inv.investigation_id)
        assert fetched is not None
        assert fetched.investigation_id == inv.investigation_id
        assert fetched.status == inv.status
        assert fetched.document_ids == inv.document_ids
        assert fetched.agent_outputs[0].agent_id == inv.agent_outputs[0].agent_id
        assert fetched.agent_outputs[0].data_hash == inv.agent_outputs[0].data_hash

    def test_list_investigations_filters_by_status(self, db_session):
        a = _make_investigation(status="created")
        b = _make_investigation(status="human_review")
        save_investigation(db_session, a)
        save_investigation(db_session, b)
        created = [i.investigation_id for i in list_investigations(db_session, status="created")]
        assert a.investigation_id in created
        assert b.investigation_id not in created

    def test_list_pending_reviews(self, db_session):
        inv = _make_investigation(status="human_review")
        save_investigation(db_session, inv)
        assert inv.investigation_id in [
            i.investigation_id for i in list_pending_reviews(db_session)
        ]

    def test_human_review_roundtrip(self, db_session):
        inv = _make_investigation()
        save_investigation(db_session, inv)
        review = HumanReview(
            review_id=new_id("REV"),
            investigation_id=inv.investigation_id,
            actor_id="qa-investigator@company.local",
            role=RoleName.QA_INVESTIGATOR,
            action=ApprovalAction.APPROVE,
            notes="Approved per QA-2026-001.",
        )
        save_human_review(db_session, review)
        reviews = list_human_reviews(db_session, investigation_id=inv.investigation_id)
        assert len(reviews) == 1
        assert reviews[0].action == ApprovalAction.APPROVE

    def test_audit_events_append_only(self, db_session):
        inv = _make_investigation()
        save_investigation(db_session, inv)
        ev1 = AuditEvent(
            event_id=new_id("EVT"), actor_id="agent-a", actor_type=ActorType.AGENT,
            action="investigation_created", entity_type="investigation",
            entity_id=inv.investigation_id, event_type="created",
        )
        ev2 = AuditEvent(
            event_id=new_id("EVT"), actor_id="qa-investigator@company.local",
            actor_type=ActorType.HUMAN, action="investigation_approved",
            entity_type="investigation", entity_id=inv.investigation_id,
            event_type="approved", previous_state="human_review", new_state="approved",
        )
        append_audit_event(db_session, ev1)
        append_audit_event(db_session, ev2)
        events = list_audit_events(db_session, entity_id=inv.investigation_id)
        assert {e.event_id for e in events} == {ev1.event_id, ev2.event_id}
        assert len(events) == 2
