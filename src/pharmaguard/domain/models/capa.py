"""CAPARecommendation — master §F/§6.

Recommendations are PROPOSED until approved by authorized personnel
(master §F, §6). Never set `approval_status` from an agent. Every
recommendation links to its hypothesis, evidence, SOP requirements and
verification method so humans can review without re-investigation.
"""

from __future__ import annotations

import time
from typing import List, Optional

from pydantic import BaseModel, Field

from ..enums import ApprovalStatus, CAPAActionType
from .sop import SOPReference


class CAPARecommendation(BaseModel):
    investigation_id: str = ""                        # linked investigation (Phase 7 artifact)
    capa_id: str = Field(min_length=1)
    hypothesis_id: str = Field(min_length=1)          # every CAPA links to a hypothesis
    action_type: CAPAActionType
    description: str = Field(min_length=1)
    expected_outcome: Optional[str] = None
    risk_considerations: Optional[str] = None
    effectiveness_check: Optional[str] = None
    verification_method: Optional[str] = None
    responsible_role: Optional[str] = None
    sop_references: List[SOPReference] = Field(default_factory=list)
    supporting_evidence_ids: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(
        default_factory=list,
        description="Explicit, never implied (master §F3 — from hypothesis, provenance)",
    )
    approval_status: ApprovalStatus = ApprovalStatus.PROPOSED
    approved_by: Optional[str] = None                  # human actor id only
    approved_at: Optional[int] = None
    rejected_by: Optional[str] = None
    rejected_at: Optional[int] = None
    notes: Optional[str] = None
    created_at: int = Field(default_factory=lambda: int(time.time()))
