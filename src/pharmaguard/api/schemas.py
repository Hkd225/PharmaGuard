"""API schemas — FastAPI request/response DTOs (master §7, §10).

Responses are domain models (master §6); these DTOs are the requests and the
summary views. AI proposals vs human-approved decisions are represented
distinctly (master §10).
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field

from pharmaguard.domain.models import (
    CAPARecommendation,
    Document,
    DocumentVersion,
    HumanReview,
    Investigation,
    InvestigationReport,
    RootCauseHypothesis,
    TimelineEvent,
    VerificationResult,
)


class CreateInvestigationRequest(BaseModel):
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    priority: int = Field(default=3, ge=1, le=5)
    document_ids: List[str] = Field(default_factory=list)
    equipment_ids: List[str] = Field(default_factory=list)
    batch_ids: List[str] = Field(default_factory=list)


class AssociateDocumentsRequest(BaseModel):
    document_ids: List[str] = Field(min_length=1)


class DocumentSummary(BaseModel):
    document_id: str
    name: str
    title: str
    doc_type: str
    status: str
    owner_role: str
    version_count: int
    approved_version: Optional[str]
    created_at: int


class InvestigationArtifacts(BaseModel):
    """Master §10 — one view per artifact type; AI outputs vs human decisions
    are distinct sections."""

    investigation: Investigation
    timeline_events: List[TimelineEvent] = Field(default_factory=list)
    hypotheses: List[RootCauseHypothesis] = Field(default_factory=list)
    capa_recommendations: List[CAPARecommendation] = Field(default_factory=list)
    reports: List[InvestigationReport] = Field(default_factory=list)
    reviews: List[HumanReview] = Field(default_factory=list)
    verification_results: List[VerificationResult] = Field(default_factory=list)
