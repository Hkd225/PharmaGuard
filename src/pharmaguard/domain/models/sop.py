"""SOPReference — master §6 (exact source reference into a stored SOP version).

`source_hash` is derived from SOP document ID, version, clause and the quoted
requirement — a SOP text change breaks the hash. It is retrieved per
SOP-Consistency Agent (master §6), advisory only (master §10).
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field, model_validator

from ..ids import sha256_of


class SOPReference(BaseModel):
    reference_id: str = Field(min_length=1)
    sop_document_id: str = Field(min_length=1)
    sop_version: str = Field(min_length=1, pattern=r"^v\d+(\.\d+)*$")
    clause_number: Optional[str] = Field(None, min_length=1)
    section: Optional[str] = Field(None, min_length=1)
    requirement_text: str = Field(min_length=1)
    scope: Optional[str] = Field(None, min_length=1)
    effective_start: Optional[str] = Field(None, min_length=1)
    effective_end: Optional[str] = Field(None, min_length=1)
    source_hash: str = Field(min_length=64, max_length=64)
    evidence_ids: List[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _hash_consistency(self) -> "SOPReference":
        expected = sha256_of("|".join([
            self.sop_document_id,
            self.sop_version,
            self.clause_number or "",
            self.section or "",
            self.requirement_text,
        ]))
        if self.source_hash != expected:
            raise ValueError("source_hash does not match SOP document/version/clause/requirement")
        return self
