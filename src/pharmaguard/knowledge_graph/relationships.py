"""Typed relationship registry — master §C.

Master §C: "Do not infer relationships merely because two entities appear in
the same document" — so the registry is the ONLY source of valid edges, and
unsupported relationships are rejected (master §C, §2.4 deterministic
governance).

Relationship shape: ``VALID_RELATIONSHIPS[source_type][relation] =
[target types]``. Master §C example (all valid):

    Deviation -OCCURRED_DURING-> Process
    Deviation -INVOLVED_EQUIPMENT-> Equipment
    Deviation -ASSOCIATED_WITH-> Batch
    Deviation -REFERENCES-> SOP
    Deviation -HAS_EVIDENCE-> Evidence
"""

from __future__ import annotations

from typing import Dict, List

VALID_RELATIONSHIPS: Dict[str, Dict[str, List[str]]] = {
    "deviation": {
        "OCCURRED_DURING": ["process"],
        "INVOLVED_EQUIPMENT": ["equipment"],
        "ASSOCIATED_WITH": ["batch"],
        "REFERENCES": ["sop"],
        "HAS_EVIDENCE": ["evidence"],
        "CORRELATED_WITH": ["historical_incident"],
        "INVOLVED_IN": ["investigation"],
    },
    "process": {
        "PERFORMED_BY": ["person_role"],
        "GOVERNED_BY": ["sop"],
        "PRODUCED": ["batch"],
    },
    "equipment": {
        "MAINTAINED_BY": ["person_role"],
        "USED_IN": ["process"],
        "ASSOCIATED_WITH": ["batch"],
    },
    "batch": {
        "MANUFACTURED_WITH": ["process"],
        "INVOLVED_IN": ["deviation"],
        "ASSOCIATED_WITH": ["equipment"],
    },
    "sop": {
        "GOVERNS": ["process"],
        "APPLIED_IN": ["investigation"],
    },
    "historical_incident": {
        "INVOLVED_EQUIPMENT": ["equipment"],
        "INVOLVED_PROCESS": ["process"],
        "INVOLVED_BATCH": ["batch"],
        "ORIGIN_DEVIATION": ["deviation"],
    },
    "root_cause_hypothesis": {
        "HAS_SUPPORTING_EVIDENCE": ["evidence"],
        "HAS_CONTRADICTING_EVIDENCE": ["evidence"],
        "OF_DEVIATION": ["deviation"],
    },
    "capa_action": {
        "RECOMMENDS_FOR": ["root_cause_hypothesis"],
        "HAS_EVIDENCE": ["evidence"],
    },
    "timeline_event": {
        "EVIDENCED_BY": ["evidence"],
    },
    "evidence": {
        "SUPPORTS": ["deviation", "root_cause_hypothesis", "timeline_event", "document"],
        "CONTRADICTS": ["root_cause_hypothesis"],
    },
    "document": {
        "DESCRIBES_PROCESS": ["process"],
        "CONTAINS_EVIDENCE": ["evidence"],
    },
    "person_role": {},
    "investigation": {
        "INVOLVED_EQUIPMENT": ["equipment"],
        "INVOLVED_BATCH": ["batch"],
        "REFERENCES_SOP": ["sop"],
        "HAS_NODE": ["deviation", "document", "sop", "equipment", "batch", "process"],
    },
}


def is_valid_relationship(source_type: str, relation: str, target_type: str) -> bool:
    try:
        validate_relationship(source_type, relation, target_type)
        return True
    except ValueError:
        return False


def validate_relationship(source_type: str, relation: str, target_type: str) -> None:
    """Deterministic relationship validation (master §C, §2.4).

    Raises ValueError for unsupported relationships — the registry is the
    only valid source; absence of evidence of co-occurrence is NOT a license
    to invent edges.
    """
    allowed = VALID_RELATIONSHIPS.get(source_type)
    if allowed is None:
        raise ValueError(f"Unsupported source node type: {source_type!r}")
    if target_type not in allowed.get(relation, []):
        raise ValueError(
            f"Unsupported relationship: {source_type} -[{relation}]-> {target_type}"
        )
