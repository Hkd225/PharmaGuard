"""HistoricalInvestigationAgent — master §4 Agent 2.

Retrieves similar historical deviations and reports similarity ONLY —
never causation (master §3.2). Deterministic PoC: similarity = shared
keyword ratio with the query terms (+ vector signal).
"""

from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..domain.ids import new_id
from ..domain.models import HistoricalIncident
from ..retrieval import HybridRetriever
from ..storage.sqlite import save_historical_incident
from .base import Agent
from .common import extract_batch_refs, extract_equipment_refs, extract_keywords, extract_process_refs, extract_timestamps


class HistoricalInvestigationInput(BaseModel):
    investigation_id: str
    equipment_refs: List[str] = Field(default_factory=list)
    batch_refs: List[str] = Field(default_factory=list)
    process_ids: List[str] = Field(default_factory=list)
    query_terms: List[str] = Field(default_factory=list)
    similarity_threshold: float = Field(default=0.1, ge=0.0, le=1.0)


class HistoricalIncidentRecord(BaseModel):
    """Master §6 `HistoricalIncident` shape + similarity (master §3.2)."""

    incident_id: Optional[str] = None
    investigation_id: Optional[str] = None
    title: str
    summary: str
    root_cause: Optional[str] = None
    date: Optional[int] = None
    equipment_ids: List[str] = Field(default_factory=list)
    process_ids: List[str] = Field(default_factory=list)
    batch_numbers: List[str] = Field(default_factory=list)
    similarity_score: float = Field(ge=0.0, le=1.0)
    similarity_note: str = ""


class HistoricalComparisonContract(BaseModel):
    incidents: List[HistoricalIncidentRecord] = Field(default_factory=list)
    similarity_analysis: str = ""


class HistoricalInvestigationAgent(Agent):
    name = "historical_investigation_agent"
    output_type = "historical_comparison"

    def input_contract(self) -> type:
        return HistoricalInvestigationInput

    def output_contract(self) -> type:
        return HistoricalComparisonContract

    def execute(
        self, input_data: HistoricalInvestigationInput, session: Optional[Session] = None
    ) -> Dict:
        if session is None:
            raise ValueError("session is required")
        retriever = HybridRetriever(self.settings)
        query = " ".join(input_data.query_terms) or "deviation investigation"
        results = retriever.retrieve(query, session, limit=20)
        query_terms = set(input_data.query_terms)
        incidents: List[HistoricalIncidentRecord] = []
        for r in results:
            if r.text.strip():
                shared = query_terms & set(extract_keywords(r.text))
                similarity = (
                    len(shared) / max(1, len(query_terms)) if query_terms else (r.rrf_score or 0.0)
                )
                similarity = min(1.0, max(0.0, similarity))
            else:
                similarity = 0.0
            if similarity < input_data.similarity_threshold:
                continue
            ts = extract_timestamps(r.text)
            hi = HistoricalIncident(
                incident_id=new_id("HI"),
                investigation_id=input_data.investigation_id,
                title=(r.text.strip().split("\n")[0][:120] or "Unnamed historical incident"),
                summary=r.text.strip()[:800],
                root_cause=None,  # never asserted without independent verification (master §6)
                date=ts[0] if ts else None,
                equipment_ids=extract_equipment_refs(r.text),
                process_ids=extract_process_refs(r.text),
                batch_numbers=extract_batch_refs(r.text),
                similarity_score=similarity,
                similarity_note=(
                    f"Similarity {similarity:.2f} vs query terms {sorted(query_terms)} "
                    "— NOT causation (master §3.2)."
                ),
            )
            save_historical_incident(session, hi)
            incidents.append(
                HistoricalIncidentRecord(
                    incident_id=hi.incident_id,
                    investigation_id=hi.investigation_id,
                    title=hi.title,
                    summary=hi.summary,
                    date=hi.date,
                    equipment_ids=hi.equipment_ids,
                    process_ids=hi.process_ids,
                    batch_numbers=hi.batch_numbers,
                    similarity_score=hi.similarity_score,
                    similarity_note=hi.similarity_note,
                )
            )
        return HistoricalComparisonContract(
            incidents=incidents,
            similarity_analysis=(
                f"Retrieved {len(incidents)} similar historical deviations "
                "(similarity reported, causation not asserted — master §3.2)."
            ),
        ).model_dump()
