"""Typed agent contracts — master §4 (agents communicate through typed contracts).

Two contracts — never loose dicts between agents:

- `AgentOutput` — every agent's output envelope, schema-validated with a
  deterministic `data_hash` (master §7: valid JSON is not proof the output is
  reliable — hence separate schema validation AND semantic verification,
  master §E).
- `RetrievalResult` — every retrieval result carries provenance (master §B).
"""

from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from .ids import sha256_of


def _canonical_json(data: Any) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


class AgentOutput(BaseModel):
    """Typed, validated output envelope for every agent (master §4)."""

    agent_id: str = Field(min_length=1)
    output_type: Literal[
        "document_analysis",
        "historical_comparison",
        "timeline",
        "root_cause_hypotheses",
        "capa_proposals",
        "sop_consistency",
        "retrieval_evidence",
        "verification_result",
        "report",
    ]
    status: Literal["completed", "failed", "partial"]
    data: Dict[str, Any]
    data_hash: str = Field(min_length=64, max_length=64)
    executed_at: int = Field(default_factory=lambda: int(time.time()))
    error: Optional[str] = None
    validator: str = Field(
        min_length=1,
        description="Name of the pydantic schema validator that passed (master §7)",
    )

    @model_validator(mode="after")
    def _hash_matches_data(self) -> "AgentOutput":
        if self.data_hash != sha256_of(_canonical_json(self.data)):
            raise ValueError("data_hash does not match canonical JSON of data")
        return self

    @classmethod
    def from_agent(
        cls,
        agent_id: str,
        output_type: str,
        data: Dict[str, Any],
        status: str = "completed",
        error: Optional[str] = None,
        validator: str = "pydantic_schema",
    ) -> "AgentOutput":
        """Build a validated output; hash computed deterministically (master §2.4)."""
        return cls(
            agent_id=agent_id,
            output_type=output_type,  # type: ignore[arg-type]
            status=status,  # type: ignore[arg-type]
            data=data,
            data_hash=sha256_of(_canonical_json(data)),
            executed_at=int(time.time()),
            error=error,
            validator=validator,
        )


class RetrievalResult(BaseModel):
    """One retrieval result — master §B: provenance on every result."""

    query_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    document_version: str = Field(min_length=1, pattern=r"^v\d+(\.\d+)*$")
    chunk_id: Optional[str] = None
    text: str = Field(min_length=1)
    section: Optional[str] = Field(None, min_length=1)
    page_number: Optional[int] = Field(None, ge=1)
    evidence_ids: List[str] = Field(default_factory=list)
    bm25_score: Optional[float] = None
    vector_score: Optional[float] = None
    rrf_score: Optional[float] = None
    retrieval_mode: Literal["bm25", "vector", "rrf", "metadata"]
    valid: bool = True
    created_at: int = Field(default_factory=lambda: int(time.time()))
