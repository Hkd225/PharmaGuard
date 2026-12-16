"""HumanReview — master §5/§9.

Every `APPROVED`/`REJECTED` investigation transition records a HumanReview
event. Agents never emit these (master §2.5, §6).
"""

from __future__ import annotations

import time

from pydantic import BaseModel, Field

from ..enums import ActorType, ApprovalAction, RoleName


class HumanReview(BaseModel):
    review_id: str = Field(min_length=1)
    investigation_id: str = Field(min_length=1)
    actor_id: str = Field(min_length=1)
    role: RoleName
    action: ApprovalAction
    notes: str = ""
    timestamp: int = Field(default_factory=lambda: int(time.time()))
    actor_type: ActorType = ActorType.HUMAN
