"""InvestigationWorkflow — master §5.

Deterministic state machine + auditing (master §5, §6, §9.4). Every
transition is validated, persisted and recorded (master §5: "Record the
reason for every transition"). Agent outputs are tracked (§D).
"""

from __future__ import annotations

import time
from typing import List, Optional

from sqlalchemy.orm import Session

from pharmaguard.domain.contracts import AgentOutput
from pharmaguard.domain.enums import ActorType, ApprovalAction, InvestigationStatus
from pharmaguard.domain.ids import new_id
from pharmaguard.domain.models import AuditEvent, Investigation
from pharmaguard.storage.sqlite import append_audit_event, save_investigation

from .lifecycle import validate_transition


class InvestigationWorkflow:
    """Master §5: controlled investigation workflow.

    AI proposes; humans approve/close (master §5/§6) — the workflow never
    sets APPROVED/REJECTED itself (enforcement: governance/policy).
    """

    def validate_transition(self, from_state, to_state, reason: str = "") -> None:
        validate_transition(from_state, to_state, reason)

    def permitted_next_states(self, state: InvestigationStatus) -> set:
        from .lifecycle import permitted_next_states

        return permitted_next_states(state)

    def is_terminal(self, state: InvestigationStatus) -> bool:
        from .lifecycle import TERMINAL_STATES

        return state in TERMINAL_STATES

    def transition(
        self,
        investigation: Investigation,
        to_state: InvestigationStatus,
        actor_id: str,
        reason: str = "",
        *,
        actor_type: ActorType = ActorType.HUMAN,
        session: Optional[Session] = None,
    ) -> Investigation:
        """Validate + perform + persist + audit a transition (master section 5/6).

        Atomic conditional update: only succeeds if the row is STILL in
        `from_state`, so concurrent transitions cannot both commit.
        """
        from_state = investigation.status
        validate_transition(from_state, to_state, reason)
        if session is not None:
            from sqlalchemy import update as _sa_update
            from ..storage.sqlite import ORMInvestigation as _ORMInv
            from ..storage.sqlite import save_investigation as _save_inv
            values = {"status": to_state.value, "updated_at": int(time.time())}
            if to_state == InvestigationStatus.APPROVED:
                values["reviewed_by"] = actor_id
                values["review_action"] = ApprovalAction.APPROVE.value
            elif to_state == InvestigationStatus.REJECTED:
                values["reviewed_by"] = actor_id
                values["review_action"] = ApprovalAction.REJECT.value
                values["rejected_by"] = actor_id
            elif to_state == InvestigationStatus.CLOSED:
                values["closed_by"] = actor_id
            persisted = session.query(_ORMInv).filter(
                _ORMInv.investigation_id == investigation.investigation_id
            ).first() is not None
            if not persisted:
                session.flush()
                persisted = session.query(_ORMInv).filter(
                    _ORMInv.investigation_id == investigation.investigation_id
                ).first() is not None
            if persisted:
                res = session.execute(
                    _sa_update(_ORMInv)
                    .where(_ORMInv.investigation_id == investigation.investigation_id)
                    .where(_ORMInv.status == from_state.value)
                    .values(**values)
                )
                if getattr(res, "rowcount", 0) != 1:
                    raise ValueError(
                        f"concurrent transition failed: no longer in {from_state.value}"
                    )
                session.flush()
            else:
                # new investigation: insert in current (from) state, then move
                investigation.status = from_state
                _save_inv(session, investigation)
                session.flush()
                res = session.execute(
                    _sa_update(_ORMInv)
                    .where(_ORMInv.investigation_id == investigation.investigation_id)
                    .where(_ORMInv.status == from_state.value)
                    .values(**values)
                )
                session.flush()
            append_audit_event(
                session,
                AuditEvent(
                    event_id=new_id("EVT"),
                    timestamp=int(time.time()),
                    actor_id=actor_id,
                    actor_type=actor_type,
                    action=f"investigation_transition:{from_state.value}->{to_state.value}",
                    entity_type="investigation",
                    entity_id=investigation.investigation_id,
                    event_type="transitioned",
                    previous_state=from_state.value,
                    new_state=to_state.value,
                    details={"reason": reason},
                ),
            )
        else:
            investigation.status = to_state
            investigation.updated_at = int(time.time())
            if to_state == InvestigationStatus.APPROVED:
                investigation.reviewed_by = actor_id
                investigation.review_action = ApprovalAction.APPROVE
            elif to_state == InvestigationStatus.REJECTED:
                investigation.reviewed_by = actor_id
                investigation.review_action = ApprovalAction.REJECT
                investigation.rejected_by = actor_id
            elif to_state == InvestigationStatus.CLOSED:
                investigation.closed_by = actor_id
        # reflect committed transition on the domain object
        investigation.status = to_state
        investigation.updated_at = int(time.time())
        if to_state == InvestigationStatus.APPROVED:
            investigation.reviewed_by = actor_id
            investigation.review_action = ApprovalAction.APPROVE
        elif to_state == InvestigationStatus.REJECTED:
            investigation.reviewed_by = actor_id
            investigation.review_action = ApprovalAction.REJECT
            investigation.rejected_by = actor_id
        elif to_state == InvestigationStatus.CLOSED:
            investigation.closed_by = actor_id
        return investigation

    def save_agent_output(
        self,
        investigation: Investigation,
        output: AgentOutput,
        session: Optional[Session] = None,
    ) -> Investigation:
        """Master §D: track agent outputs; preserve intermediate results."""
        investigation.agent_outputs = [
            o for o in investigation.agent_outputs if o.agent_id != output.agent_id
        ] + [output]
        investigation.updated_at = int(time.time())
        if session is not None:
            save_investigation(session, investigation)
            append_audit_event(
                session,
                AuditEvent(
                    event_id=new_id("EVT"),
                    timestamp=int(time.time()),
                    actor_id=output.agent_id,
                    actor_type=ActorType.AGENT,
                    action="agent_output_saved",
                    entity_type="investigation",
                    entity_id=investigation.investigation_id,
                    event_type="updated",
                    details={
                        "agent_id": output.agent_id,
                        "status": output.status,
                        "output_type": output.output_type,
                    },
                ),
            )
        return investigation
