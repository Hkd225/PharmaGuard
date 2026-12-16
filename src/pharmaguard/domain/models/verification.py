"""VerificationResult + CheckResult — master §E (Evidence Verification Engine).

Verification is *deterministic* for identity/source integrity (master §E,
§2.4) and *separately evaluated* for semantic support. The app never treats
an LLM verification result as mathematical proof (master §E).
"""

from __future__ import annotations

import time
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from ..ids import new_id

CheckStatus = Literal["PASSED", "FAILED", "SKIPPED", "NOT_VERIFIED"]

CheckType = Literal[
    "citation_exists",        # cited evidence_id exists in store (deterministic)
    "document_exists",        # cited document_id exists (deterministic)
    "version_matches",        # cited version == stored version (deterministic)
    "page_section_valid",     # page/section within document bounds (deterministic)
    "quote_matches_source",   # exact_quote matches source_hash + stored text (deterministic)
    "evidence_supports_claim",  # claim ↔ evidence support assessment (separate semantic check)
    "contradictions_present",   # counter-evidence is surfaced, not omitted (deterministic)
    "hypothesis_distinct",      # hypotheses are distinct & defensible (transparent criteria)
]


class CheckResult(BaseModel):
    check_id: str = Field(min_length=1, default_factory=lambda: new_id("CHK"))
    check_type: CheckType
    subject_id: str = Field(min_length=1)
    status: CheckStatus = "PASSED"
    detail: str = ""
    evidence_refs: List[str] = Field(default_factory=list)


class VerificationResult(BaseModel):
    verification_id: str = Field(min_length=1)
    investigation_id: str = Field(min_length=1)
    verified_at: int = Field(default_factory=lambda: int(time.time()))
    verifier_agent_id: str = Field(min_length=1)
    checks: List[CheckResult] = Field(default_factory=list)
    all_passed: bool = True
    summary: Optional[str] = None
    verified_by_human: bool = False
    verified_by_human_at: Optional[int] = None

    @model_validator(mode="after")
    def _compute_all_passed(self) -> "VerificationResult":
        self.all_passed = all(c.status != "FAILED" for c in self.checks) if self.checks else True
        return self
