"""SOPConsistencyAgent — master §4 Agent 6.

Retrieves applicable SOP requirements — authoritative SOPs only (master §8)
— and performs an ADVISORY comparison
(CONSISTENT / POTENTIAL_CONFLICT / INSUFFICIENT_INFORMATION — master §10;
advisory, not a compliance certification). Deterministic PoC: token-overlap
alignment heuristic.
"""

from __future__ import annotations

from typing import Dict, List

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..domain.enums import DocumentType, SOPConsistencyStatus
from ..domain.ids import new_id, sha256_of
from ..domain.models import CAPARecommendation, SOPReference
from ..retrieval import HybridRetriever
from ..storage.sqlite import get_document
from .common import extract_keywords
from .base import Agent


class SOPConsistencyInput(BaseModel):
    investigation_id: str
    recommendations: List[CAPARecommendation] = Field(default_factory=list)


class SOPConsistencyContract(BaseModel):
    status: SOPConsistencyStatus
    sop_references: List[SOPReference] = Field(default_factory=list)
    conflicts: List[str] = Field(default_factory=list)
    checked_actions: List[str] = Field(default_factory=list)


class SOPConsistencyAgent(Agent):
    name = "sop_consistency_agent"
    output_type = "sop_consistency"

    def input_contract(self) -> type:
        return SOPConsistencyInput

    def output_contract(self) -> type:
        return SOPConsistencyContract

    def execute(
        self, input_data: SOPConsistencyInput, session: Optional[Session] = None
    ) -> Dict:
        if session is None:
            raise ValueError("session is required")
        sop_refs: List[SOPReference] = []
        conflicts: List[str] = []
        checked: List[str] = []
        if not input_data.recommendations:
            return SOPConsistencyContract(
                status=SOPConsistencyStatus.INSUFFICIENT_INFORMATION,
            ).model_dump()
        retriever = HybridRetriever(self.settings)
        for rec in input_data.recommendations:
            results = retriever.retrieve(rec.description or rec.action_type.value, session, limit=5)
            sop_texts: List[str] = []
            for r in results:
                doc = get_document(session, r.document_id)
                # Authoritative SOPs only (master §8).
                if doc is None or doc.doc_type != DocumentType.SOP or doc.approved_version is None:
                    continue
                ref = SOPReference(
                    reference_id=new_id("SOPREF"),
                    sop_document_id=r.document_id,
                    sop_version=r.document_version,
                    clause_number=r.section,
                    section=r.section,
                    requirement_text=r.text,
                    source_hash=sha256_of(
                        "|".join([
                            r.document_id, r.document_version,
                            r.section or "", r.section or "", r.text,
                        ])
                    ),
                    evidence_ids=[r.chunk_id],
                )
                sop_refs.append(ref)
                sop_texts.append(r.text)
            checked.append(rec.capa_id)
            rec_tokens = set(extract_keywords(rec.description))
            aligned = any(
                len(rec_tokens & set(extract_keywords(t))) >= 2 for t in sop_texts
            )
            if not sop_texts:
                conflicts.append(f"{rec.capa_id}: no applicable SOP requirements retrieved (master §6)")
            elif not aligned:
                conflicts.append(f"{rec.capa_id}: recommendation does not align with retrieved SOP text")
        if not sop_refs:
            status = SOPConsistencyStatus.INSUFFICIENT_INFORMATION
        elif conflicts:
            status = SOPConsistencyStatus.POTENTIAL_CONFLICT
        else:
            status = SOPConsistencyStatus.CONSISTENT
        return SOPConsistencyContract(
            status=status,
            sop_references=sop_refs,
            conflicts=conflicts,
            checked_actions=checked,
        ).model_dump()
