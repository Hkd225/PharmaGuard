"""Unit tests — Governance & Workflow (master §2.4, §5, §6, §9).

Deterministic (no LLM). Tests RBAC, human-only approvals, lifecycle
transitions, audit trail.
"""

from __future__ import annotations

import pytest

from pharmaguard.domain.enums import (
    ActorType,
    InvestigationStatus,
    RoleName,
)
from pharmaguard.domain.ids import new_id
from pharmaguard.domain.models import Investigation
from pharmaguard.governance import (
    AuditLogger,
    PolicyEngine,
    APPROVE_DOCUMENT_VERSION,
    APPROVE_INVESTIGATION,
    CREATE_INVESTIGATION,
    REJECT_INVESTIGATION,
    RUN_AGENTS,
    SAVE_INVESTIGATION,
    UPLOAD_DOCUMENT,
)
from pharmaguard.orchestration import (
    InvestigationWorkflow,
    TERMINAL_STATES,
    permitted_next_states,
)
from pharmaguard.orchestration.lifecycle import LIFECYCLE_ORDER
from pharmaguard.storage.sqlite import (
    get_investigation,
    list_audit_events,
    save_investigation,
)


def _inv(status: InvestigationStatus = InvestigationStatus.CREATED) -> Investigation:
    return Investigation(
        investigation_id=new_id("INV"),
        title="Deviation during Campaign C42",
        description="Deterministic synthetic test",
        status=status,
    )


def _advance_to_human_review(wf, inv, session) -> None:
    for st in [
        InvestigationStatus.DOCUMENT_COLLECTION,
        InvestigationStatus.DOCUMENT_PROCESSING,
        InvestigationStatus.RETRIEVAL,
        InvestigationStatus.HISTORICAL_ANALYSIS,
        InvestigationStatus.TIMELINE_RECONSTRUCTION,
        InvestigationStatus.ROOT_CAUSE_ANALYSIS,
        InvestigationStatus.EVIDENCE_VERIFICATION,
        InvestigationStatus.CAPA_RECOMMENDATION,
        InvestigationStatus.SOP_CONSISTENCY_CHECK,
        InvestigationStatus.REPORT_GENERATION,
        InvestigationStatus.HUMAN_REVIEW,
    ]:
        wf.transition(inv, st, actor_id="qa@x.com", session=session)


class TestPolicyEngine:
    def test_roles_and_actions(self):
        policy = PolicyEngine()
        assert policy.can(RoleName.QA_INVESTIGATOR, CREATE_INVESTIGATION)
        assert policy.can(RoleName.QA_INVESTIGATOR, RUN_AGENTS)
        assert policy.can(RoleName.QA_INVESTIGATOR, SAVE_INVESTIGATION)
        assert not policy.can(RoleName.QA_INVESTIGATOR, APPROVE_INVESTIGATION)
        assert not policy.can(RoleName.QA_INVESTIGATOR, UPLOAD_DOCUMENT) is False  # allowed
        assert policy.can(RoleName.QA_APPROVER, APPROVE_INVESTIGATION)
        assert not policy.can(RoleName.QA_REVIEWER, APPROVE_INVESTIGATION)
        assert not policy.can(RoleName.SYSTEM, APPROVE_INVESTIGATION)  # AI never approves
        assert policy.can(RoleName.SYSTEM, RUN_AGENTS)

    def test_require_raises(self):
        policy = PolicyEngine()
        with pytest.raises(PermissionError):
            policy.require(RoleName.QA_INVESTIGATOR, APPROVE_INVESTIGATION)

    def test_human_approval_roles(self):
        policy = PolicyEngine()
        # Master §5/§6: approvals are human-only.
        policy.assert_human_approval(RoleName.QA_APPROVER, APPROVE_INVESTIGATION)
        with pytest.raises(PermissionError):
            policy.assert_human_approval(RoleName.SYSTEM, APPROVE_INVESTIGATION)
        with pytest.raises(PermissionError):
            policy.assert_human_approval(RoleName.QA_INVESTIGATOR, APPROVE_INVESTIGATION)


class TestWorkflow:
    def test_valid_lifecycle_happy_path(self, db_session):
        wf = InvestigationWorkflow()
        inv = _inv()
        seq = [
            InvestigationStatus.DOCUMENT_COLLECTION,
            InvestigationStatus.DOCUMENT_PROCESSING,
            InvestigationStatus.RETRIEVAL,
            InvestigationStatus.HISTORICAL_ANALYSIS,
            InvestigationStatus.TIMELINE_RECONSTRUCTION,
            InvestigationStatus.ROOT_CAUSE_ANALYSIS,
            InvestigationStatus.EVIDENCE_VERIFICATION,
            InvestigationStatus.CAPA_RECOMMENDATION,
            InvestigationStatus.SOP_CONSISTENCY_CHECK,
            InvestigationStatus.REPORT_GENERATION,
            InvestigationStatus.HUMAN_REVIEW,
        ]
        for st in seq:
            wf.transition(inv, st, actor_id="qa@x.com", session=db_session)
            assert inv.status == st
        # Human approval (master §5, §6).
        wf.transition(inv, InvestigationStatus.APPROVED, actor_id="qa-ap@x.com", session=db_session)
        assert inv.status == InvestigationStatus.APPROVED
        assert inv.reviewed_by == "qa-ap@x.com"
        wf.transition(inv, InvestigationStatus.CLOSED, actor_id="qa-ap@x.com", session=db_session)
        assert inv.closed_by == "qa-ap@x.com"
        # Persisted transitions.
        got = get_investigation(db_session, inv.investigation_id)
        assert got is not None and got.status == InvestigationStatus.CLOSED

    def test_reject_path(self, db_session):
        wf = InvestigationWorkflow()
        inv = _inv()
        _advance_to_human_review(wf, inv, db_session)
        assert inv.status == InvestigationStatus.HUMAN_REVIEW
        wf.transition(inv, InvestigationStatus.REJECTED, actor_id="qa-ap@x.com", session=db_session)
        assert inv.rejected_by == "qa-ap@x.com"

    def test_invalid_transition_rejected_and_state_unchanged(self, db_session):
        wf = InvestigationWorkflow()
        inv = _inv()
        save_investigation(db_session, inv)
        with pytest.raises(ValueError):
            wf.transition(inv, InvestigationStatus.APPROVED, actor_id="qa@x.com", session=db_session)
        with pytest.raises(ValueError):
            wf.transition(inv, InvestigationStatus.ROOT_CAUSE_ANALYSIS, actor_id="qa@x.com", session=db_session)
        with pytest.raises(ValueError):
            wf.transition(inv, InvestigationStatus.CLOSED, actor_id="qa@x.com", session=db_session)
        assert inv.status == InvestigationStatus.CREATED

    def test_terminal_states_no_outgoing_transitions(self):
        for st in TERMINAL_STATES:
            assert permitted_next_states(st) == set()

    def test_permitted_next_states(self):
        # Master §5: exception states reachable from any non-terminal state.
        assert permitted_next_states(InvestigationStatus.CREATED) == {
            InvestigationStatus.DOCUMENT_COLLECTION,
            InvestigationStatus.ABORTED,
            InvestigationStatus.INSUFFICIENT_EVIDENCE,
            InvestigationStatus.VERIFICATION_FAILED,
            InvestigationStatus.NEEDS_MORE_INFORMATION,
        }
        assert set(permitted_next_states(InvestigationStatus.HUMAN_REVIEW)) == {
            InvestigationStatus.APPROVED,
            InvestigationStatus.REJECTED,
            InvestigationStatus.ABORTED,
            InvestigationStatus.INSUFFICIENT_EVIDENCE,
            InvestigationStatus.VERIFICATION_FAILED,
            InvestigationStatus.NEEDS_MORE_INFORMATION,
        }
        assert permitted_next_states(InvestigationStatus.REPORT_GENERATION) == {
            InvestigationStatus.HUMAN_REVIEW,
            InvestigationStatus.ABORTED,
            InvestigationStatus.INSUFFICIENT_EVIDENCE,
            InvestigationStatus.VERIFICATION_FAILED,
            InvestigationStatus.NEEDS_MORE_INFORMATION,
        }

    def test_exception_states_reachable_from_any_non_terminal_state(self):
        for st in LIFECYCLE_ORDER:
            if st in TERMINAL_STATES:
                continue
            nxt = permitted_next_states(st)
            assert InvestigationStatus.INSUFFICIENT_EVIDENCE in nxt
            assert InvestigationStatus.ABORTED in nxt

    def test_transitions_recorded_in_audit(self, db_session):
        wf = InvestigationWorkflow()
        inv = _inv()
        save_investigation(db_session, inv)
        wf.transition(inv, InvestigationStatus.DOCUMENT_COLLECTION,
                      actor_id="qa@x.com", reason="test", session=db_session)
        events = list_audit_events(db_session, entity_id=inv.investigation_id)
        trans = [e for e in events if e.event_type == "transitioned"]
        assert len(trans) == 1
        assert trans[0].previous_state == "created"
        assert trans[0].new_state == "document_collection"
        assert trans[0].details["reason"] == "test"

    def test_save_agent_output_tracked(self, db_session):
        from pharmaguard.domain.contracts import AgentOutput

        wf = InvestigationWorkflow()
        inv = _inv()
        save_investigation(db_session, inv)
        out = AgentOutput.from_agent("doc_agent", "document_analysis", {"n": 1})
        wf.save_agent_output(inv, out, session=db_session)
        got = get_investigation(db_session, inv.investigation_id)
        assert got is not None
        assert [o.agent_id for o in got.agent_outputs] == ["doc_agent"]
        events = list_audit_events(db_session, entity_id=inv.investigation_id)
        assert any(e.event_type == "updated" for e in events)


class TestAuditLogger:
    def test_records_events(self, db_session):
        logger = AuditLogger()
        ev = logger.record(
            db_session, actor_id="qa@x.com", action="investigation_created",
            entity_type="investigation", entity_id="INV-1", event_type="created",
        )
        assert ev.actor_type == ActorType.HUMAN
        assert list_audit_events(db_session, entity_id="INV-1") == [ev]

    def test_disabled_logger_skips_persist(self, db_session):
        logger = AuditLogger(enabled=False)
        logger.record(
            db_session, actor_id="a", action="x", entity_type="investigation",
            entity_id="INV-DISABLED", event_type="created",
        )
        assert list_audit_events(db_session, entity_id="INV-DISABLED") == []
