"""AuditLogger — master §9.4.

Every workflow transition, human review, document classification and agent
execution is recorded as an append-only audit event (master §9.4). Records
include: investigation ID, actor, event type, timestamp, previous/new state,
verification outcome (master §9.4).
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from pharmaguard.domain.enums import ActorType
from pharmaguard.domain.ids import new_id
from pharmaguard.domain.models import AuditEvent
from pharmaguard.storage.sqlite import append_audit_event


class AuditLogger:
    def __init__(self, enabled: bool = True):
        self.enabled = enabled

    def record(
        self,
        session: Session,
        *,
        actor_id: str,
        action: str,
        entity_type: str,
        entity_id: str,
        actor_type: ActorType = ActorType.HUMAN,
        event_type: str = "audited",
        previous_state: Optional[str] = None,
        new_state: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        output_hash: Optional[str] = None,
    ) -> AuditEvent:
        event = AuditEvent(
            event_id=new_id("EVT"),
            actor_id=actor_id,
            actor_type=actor_type,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            event_type=event_type,
            previous_state=previous_state,
            new_state=new_state,
            details=details or {},
            output_hash=output_hash,
        )
        if self.enabled:
            append_audit_event(session, event)
        return event
