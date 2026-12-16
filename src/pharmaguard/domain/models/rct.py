"""RootCauseHypothesis — master §6/§3.2.

Critical rule (master §2.2): a hypothesis is *always* a CANDIDATE. Only the
Evidence Verification Engine + human review move it to ACCEPTED. Hypotheses
never cite facts as proven — they cite supporting and contradicting evidence
(master §6) and list missing information (master §4, §8).
"""

from __future__ import annotations

import time
from typing import List

from pydantic import BaseModel, Field

from ..enums import (
    ConfidenceLevel,
    HypothesisStatus,
    Methodology,
)


class RootCauseHypothesis(BaseModel):
    hypothesis_id: str = Field(min_length=1)
    investigation_id: str = Field(min_length=1)
    rank: int = Field(ge=1, le=3, description="1 = most confident; at most 3 (master §4)")
    description: str = Field(min_length=1)
    method: Methodology = Methodology.MULTI_METHOD
    supporting_evidence_ids: List[str] = Field(default_factory=list)
    historical_incident_ids: List[str] = Field(
        default_factory=list,
        description="Related historical incidents — separate ID space, master §F2",
    )
    contradicting_evidence_ids: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list, description="Explicit, never implied (master §2.2)")
    confidence_assessment: ConfidenceLevel = ConfidenceLevel.INSUFFICIENT
    missing_information: List[str] = Field(default_factory=list)
    status: HypothesisStatus = HypothesisStatus.CANDIDATE
    reasoning_summary: str = ""  # agent output; may be empty (human fills via review)
    source_agent_id: str = Field(default="root_cause_agent")
    created_at: int = Field(default_factory=lambda: int(time.time()))
