"""TimelineEvent — master §6.

Event types mirror master §5 lifecycle nouns. `event_time` is epoch seconds
(UTC-normalized by the Timeline Agent, master §3.2/§A). `is_conflicting`
records detected timestamp conflicts for human review (master §A).
"""

from __future__ import annotations

import time
from typing import Literal, Optional

from pydantic import BaseModel, Field


class TimelineEvent(BaseModel):
    event_id: str = Field(min_length=1)
    investigation_id: str = Field(min_length=1)
    event_type: Literal[
        "deviation_observed",
        "batch_release_attempt",
        "equipment_issue",
        "procedure_change",
        "alert_received",
        "evidence_collected",
        "timeline_gap",
        "conflict_detected",
        "investigation_closed",
    ] = "evidence_collected"
    description: str = Field(min_length=1)
    event_time: Optional[int] = Field(None, description="epoch seconds (UTC-normalized)")
    timezone: Optional[str] = Field(None, min_length=1, description="IANA tz of source, if known")
    source_ref: Optional[str] = Field(None, min_length=1)
    evidence_ids: list[str] = Field(default_factory=list)
    # D4 — structured observation fields (master §F2/§D4 remediation).
    entity: Optional[str] = Field(None, description="Measured entity (e.g., sensor/equipment)")
    parameter: Optional[str] = Field(None, description="Measured parameter (e.g., temperature)")
    value: Optional[float] = Field(None, description="Measured value when explicitly reported")
    unit: Optional[str] = Field(None, description="Measurement unit when explicitly reported")
    is_conflicting: bool = Field(default=False, description="Conflicting timestamps (master §5/§A)")
    source_agent_id: str = Field(default="timeline_agent")
    created_at: int = Field(default_factory=lambda: int(time.time()))
