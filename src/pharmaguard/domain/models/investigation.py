"""Investigation — master §6 aggregate + §5 lifecycle.

State transitions are validated by the state machine (master §5): all
terminal states require an authorized human approval event (master §6, §2.5).
"""

from __future__ import annotations

import time
from typing import List, Optional

from pydantic import BaseModel, Field

from ..contracts import AgentOutput
from ..enums import ApprovalAction, InvestigationStatus


class Investigation(BaseModel):
    investigation_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    priority: int = Field(default=3, ge=1, le=5)
    status: InvestigationStatus = InvestigationStatus.CREATED
    deviation_id: Optional[str] = None
    document_ids: List[str] = Field(default_factory=list)
    equipment_ids: List[str] = Field(default_factory=list)
    batch_ids: List[str] = Field(default_factory=list)
    active_agents: List[str] = Field(default_factory=list)
    agent_outputs: List[AgentOutput] = Field(
        default_factory=list,
        description="Intermediate results preserved (master §D), keyed by agent_id",
    )
    timeline_event_ids: List[str] = Field(default_factory=list)
    hypothesis_ids: List[str] = Field(default_factory=list)
    capa_ids: List[str] = Field(default_factory=list)
    verification_ids: List[str] = Field(default_factory=list)
    report_id: Optional[str] = None
    review_requested_at: Optional[int] = None
    review_action: Optional[ApprovalAction] = None
    reviewed_by: Optional[str] = None
    rejected_by: Optional[str] = None
    closed_by: Optional[str] = None
    owner_actor_id: Optional[str] = None
    created_at: int = Field(default_factory=lambda: int(time.time()))
    updated_at: int = Field(default_factory=lambda: int(time.time()))
