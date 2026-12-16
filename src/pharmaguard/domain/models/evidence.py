"""Evidence — master §2.1 + §6.

Every material factual claim in the system cites evidence. This model is the
unit of evidence: full locator + quote + derived `source_hash`. A tampered
quote breaks the hash (master §2.4, §9.4). `verification_status` is separate
— claim support is assessed by the Evidence Verification Engine (master §E),
never delegated to an LLM (master §7, §2.4).
"""

from __future__ import annotations

import time
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from ..enums import ConfidenceLevel, EvidenceStatus, EvidenceSupport, ExtractionMethod
from ..ids import sha256_of


def _require_non_blank(v: str) -> str:
    if not isinstance(v, str) or not v.strip():
        raise ValueError("exact_quote must be a non-blank string")
    return v


class Evidence(BaseModel):
    evidence_id: str = Field(min_length=1)
    investigation_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    document_version: str = Field(min_length=1, pattern=r"^v\d+(\.\d+)*$")
    page_number: Optional[int] = Field(None, ge=1)
    section: Optional[str] = Field(None, min_length=1)
    exact_quote: str = Field(min_length=1)
    source_hash: str = Field(default="", max_length=64)
    timestamp: Optional[int] = Field(None, description="epoch seconds of the evidence event")
    extraction_method: ExtractionMethod = ExtractionMethod.PDF_TEXT
    verification_status: EvidenceStatus = EvidenceStatus.PENDING
    confidence: Optional[ConfidenceLevel] = None
    support: Optional[EvidenceSupport] = None
    cited_by: List[str] = Field(default_factory=list, description="hypothesis ids citing this evidence")
    ingested_by: str = Field(default="document_analysis")
    created_at: int = Field(default_factory=lambda: int(time.time()))

    @field_validator("exact_quote", mode="before")
    @classmethod
    def _reject_blank_quote(cls, v: object) -> str:
        return _require_non_blank(v)

    @model_validator(mode="after")
    def _derive_or_verify_source_hash(self) -> "Evidence":
        expected = sha256_of("|".join([
            self.document_id,
            self.document_version,
            str(self.page_number or ""),
            str(self.section or ""),
            self.exact_quote,
        ]))
        if not self.source_hash:
            self.source_hash = expected  # deterministic identity (master §2.4)
        elif self.source_hash != expected:
            raise ValueError("source_hash does not match document/version/page/section/quote")
        return self
