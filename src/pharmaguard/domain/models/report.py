"""InvestigationReport — master §6.

Reports are generated in DRAFT state (master §A), then a human flips to FINAL.
`content_hash` is derived from `content` (master §2.4). Export paths point to
the document store, never to executable artifacts (master §A).
"""

from __future__ import annotations

import time
from typing import List, Optional

from pydantic import BaseModel, Field, model_validator

from ..enums import ReportStatus
from ..ids import sha256_of


class InvestigationReport(BaseModel):
    report_id: str = Field(min_length=1)
    investigation_id: str = Field(min_length=1)
    status: ReportStatus = ReportStatus.DRAFT
    generated_at: int = Field(default_factory=lambda: int(time.time()))
    generated_by: str = Field(default="report_agent")
    version: int = Field(default=1, ge=1)
    content: str = Field(default="")
    content_hash: str = Field(default="", max_length=64)
    exported_to: List[str] = Field(default_factory=list)
    approved_by: Optional[str] = None
    approved_at: Optional[int] = None
    superseded_by: Optional[str] = None

    @model_validator(mode="after")
    def _hash_consistency(self) -> "InvestigationReport":
        if self.content_hash:
            if self.content_hash != sha256_of(self.content):
                raise ValueError("content_hash does not match content")
        elif self.content:
            self.content_hash = sha256_of(self.content)
        return self
