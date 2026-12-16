"""AuditEvent — master §9.4 (append-only audit trail).

Recorded fields per master: investigation/actor/event/timestamp, input
references, output hash, model identifier, prompt version, verification
outcome, workflow transition. `chain_id` is reserved for hash chaining —
documented as non-authoritative in docs/limitations.md (master §9.4).
"""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field

from ..enums import ActorType


class AuditEvent(BaseModel):
    event_id: str = Field(min_length=1)
    timestamp: int = Field(default_factory=lambda: int(time.time()))
    actor_id: str = Field(min_length=1)
    actor_type: ActorType = ActorType.AGENT
    action: str = Field(min_length=1)
    entity_type: str = Field(min_length=1)
    entity_id: str = Field(min_length=1)
    event_type: str = Field(
        default="audited",
        description="created|updated|transitioned|approved|rejected|reviewed|deleted|accessed|exported",
    )
    previous_state: Optional[str] = None
    new_state: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    output_hash: Optional[str] = Field(
        None,
        description="sha256 of the material output (master §9.4)",
    )
    chain_id: Optional[str] = Field(
        None,
        description="Hash-chain identifier (see event_hash/previous_hash).",
    )
    actor_role: Optional[str] = None
    previous_hash: Optional[str] = None
    event_hash: Optional[str] = None
