"""HistoricalIncident — master §6.

Similarity (equipment/process/symptom overlap) is reported separately from
causation: `similarity_score` is agent-assessed only; no root cause is
inherited without its own verified evidence (master §3.2/§A).
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class HistoricalIncident(BaseModel):
    incident_id: str = Field(min_length=1)
    investigation_id: str = Field(min_length=1, description="Investigation that produced the record")
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    root_cause: Optional[str] = Field(None, description="Only if independently verified")
    date: Optional[int] = Field(None, description="event date, epoch seconds")
    equipment_ids: List[str] = Field(default_factory=list)
    process_ids: List[str] = Field(default_factory=list)
    batch_numbers: List[str] = Field(default_factory=list)
    similarity_score: float = Field(0.0, ge=0.0, le=1.0, description="NOT causation (master §3.2)")
    similarity_note: Optional[str] = Field(None, min_length=1)
