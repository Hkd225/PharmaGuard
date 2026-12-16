"""KG schemas — master §C.

Typed nodes/edges with provenance (master §C: "Each relationship must retain
provenance"). Node types cover the master §C list (Deviations, Documents,
SOPs, Equipment, Batches, Processes, Environmental conditions, Person roles,
Historical incidents, Root-cause hypotheses, CAPA actions) plus `evidence`
and `investigation` for citation-traceability (master §E).
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from ..domain.ids import new_id

NodeType = Literal[
    "deviation",
    "document",
    "sop",
    "equipment",
    "batch",
    "process",
    "environmental_condition",
    "person_role",
    "historical_incident",
    "root_cause_hypothesis",
    "capa_action",
    "evidence",
    "investigation",
    "timeline_event",
]

NODE_ID_PREFIXES: Dict[str, str] = {
    "deviation": "DEV",
    "document": "DOC",
    "sop": "SOP",
    "equipment": "EQ",
    "batch": "B",
    "process": "PROC",
    "environmental_condition": "ENV",
    "person_role": "PERS",
    "historical_incident": "HI",
    "root_cause_hypothesis": "H",
    "capa_action": "CAPA",
    "evidence": "EV",
    "investigation": "INV",
    "timeline_event": "TEV",
}


def new_graph_node_id(entity_type: str) -> str:
    """Stable-readable KG node ID: ``PREFIX-HEX12`` (master §2.4)."""
    prefix = NODE_ID_PREFIXES.get(entity_type, entity_type.upper()[:4])
    return new_id(prefix)


class GraphNode(BaseModel):
    """Master §C — typed node (attributes + provenance).

    Attributes are entity-specific, validated per phase (e.g., severity on
    deviations); provenance links the node to evidence IDs (master §C).
    """

    node_id: str = Field(min_length=1)
    entity_type: NodeType
    attributes: Dict[str, Any] = Field(default_factory=dict)
    provenance_evidence_ids: List[str] = Field(default_factory=list)
    investigation_id: Optional[str] = None
    created_at: int = Field(default_factory=lambda: int(time.time()))


class GraphEdge(BaseModel):
    """Master §C — typed edge with provenance; endpoints validated."""

    edge_id: str = Field(min_length=1)
    source_node_id: str = Field(min_length=1)
    target_node_id: str = Field(min_length=1)
    relation: str = Field(min_length=1)
    source_type: NodeType
    target_type: NodeType
    attributes: Dict[str, Any] = Field(default_factory=dict)
    provenance_evidence_ids: List[str] = Field(default_factory=list)
    investigation_id: Optional[str] = None
    created_at: int = Field(default_factory=lambda: int(time.time()))
