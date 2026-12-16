"""DocumentAnalysisAgent — master §4 Agent 1.

Deterministic PoC implementation: extracts observations (timestamps,
equipment/batch/SOP refs, relevant chunks) from retrieved chunk texts using
the shared extractors (master §4, §A).
"""

from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..domain.enums import DocumentType
from ..retrieval import HybridRetriever
from ..storage.sqlite import get_document
from .base import Agent
from .common import (
    extract_batch_refs,
    extract_equipment_refs,
    extract_sop_refs,
    extract_timestamps,
)


class DocumentAnalysisInput(BaseModel):
    investigation_id: str
    document_ids: List[str] = Field(default_factory=list)
    query_terms: List[str] = Field(default_factory=list)
    max_chunks_per_doc: int = Field(default=8, ge=1, le=50)


class DocumentObservation(BaseModel):
    """Master §4 Agent 1 output — one per analyzed document."""

    document_id: str
    document_version: str
    document_type: DocumentType
    timestamps: List[int] = Field(default_factory=list)
    equipment_refs: List[str] = Field(default_factory=list)
    batch_refs: List[str] = Field(default_factory=list)
    sop_refs: List[str] = Field(default_factory=list)
    relevant_chunks: List[str] = Field(default_factory=list)
    evidence_quotes: List[str] = Field(
        default_factory=list,
        description="Retrieved source text used for deterministic sufficiency signals",
    )


class DocumentAnalysisOutput(BaseModel):
    observations: List[DocumentObservation] = Field(default_factory=list)
    document_count: int = 0
    warning: Optional[str] = None


class DocumentAnalysisAgent(Agent):
    name = "document_analysis_agent"
    output_type = "document_analysis"

    def input_contract(self) -> type:
        return DocumentAnalysisInput

    def output_contract(self) -> type:
        return DocumentAnalysisOutput

    def execute(
        self, input_data: DocumentAnalysisInput, session: Optional[Session] = None
    ) -> Dict:
        if session is None:
            raise ValueError("session is required (master §D: agents persist via storage)")
        retriever = HybridRetriever(self.settings)
        query = " ".join(input_data.query_terms) or "deviation"
        observations: List[DocumentObservation] = []
        for doc_id in input_data.document_ids:
            doc = get_document(session, doc_id)
            if doc is None:
                continue
            version = doc.approved_version or doc.current_version
            if version is None:
                continue
            results = retriever.retrieve(
                query, session,
                document_ids={doc_id},
                document_versions={version.version},
                limit=input_data.max_chunks_per_doc,
            )
            text = "\n".join(r.text for r in results)
            observations.append(
                DocumentObservation(
                    document_id=doc_id,
                    document_version=version.version,
                    document_type=doc.doc_type,
                    timestamps=extract_timestamps(text),
                    equipment_refs=extract_equipment_refs(text),
                    batch_refs=extract_batch_refs(text),
                    sop_refs=extract_sop_refs(text),
                    relevant_chunks=[r.chunk_id for r in results],
                    evidence_quotes=[r.text for r in results[:5]],
                )
            )
        return DocumentAnalysisOutput(
            observations=observations,
            document_count=len(observations),
        ).model_dump()
