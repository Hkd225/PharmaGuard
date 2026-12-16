"""TimelineReconstructionAgent — master §4 Agent 3.

Collects timestamped events, detects conflicting timestamps, and produces a
chronological timeline with evidence references (master §4, §A).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from ..domain.ids import sha256_of
from ..domain.models import TimelineEvent
from ..retrieval import HybridRetriever
from ..storage.evidence_repository import EvidenceRepository
from ..storage.sqlite import get_document
from .base import Agent
from .common import (
    extract_timestamp_measurement_pairs,
    extract_timestamps,
    format_epoch,
)


class TimelineReconstructionInput(BaseModel):
    investigation_id: str
    document_ids: List[str] = Field(default_factory=list)
    query_terms: List[str] = Field(default_factory=list)


class TimelineContract(BaseModel):
    timeline_events: List[TimelineEvent] = Field(default_factory=list)
    conflicting_events: List[TimelineEvent] = Field(default_factory=list)
    missing_temporal_info: List[str] = Field(default_factory=list)


class TimelineReconstructionAgent(Agent):
    name = "timeline_reconstruction_agent"
    output_type = "timeline"

    def input_contract(self) -> type:
        return TimelineReconstructionInput

    def output_contract(self) -> type:
        return TimelineContract

    def execute(
        self, input_data: TimelineReconstructionInput, session: Optional[Session] = None
    ) -> Dict:
        if session is None:
            raise ValueError("session is required")
        retriever = HybridRetriever(self.settings)
        query = " ".join(input_data.query_terms) or "deviation"
        events: List[TimelineEvent] = []
        seen_events: set[str] = set()
        missing: List[str] = []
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
                limit=10,
            )
            for r in results:
                ts = extract_timestamps(r.text)
                if not ts:
                    if r.chunk_id not in missing:
                        missing.append(r.chunk_id)
                    continue
                if not ts:
                    continue
                evidence = EvidenceRepository(session).materialize(
                    r, input_data.investigation_id
                )
                for t, meas in extract_timestamp_measurement_pairs(r.text):
                    # Stable identity: the same source + timestamp + measurement
                    # is one event, even if the chunk is retrieved repeatedly.
                    identity = "|".join([
                        r.chunk_id,
                        str(t),
                        str((meas or {}).get("entity") or ""),
                        str((meas or {}).get("value") if meas else ""),
                        str((meas or {}).get("unit") or ""),
                    ])
                    if identity in seen_events:
                        continue
                    seen_events.add(identity)
                    events.append(
                        TimelineEvent(
                            event_id="TEV-" + sha256_of(identity)[:12].upper(),
                            investigation_id=input_data.investigation_id,
                            event_type=(
                                "deviation_observed"
                                if "deviation" in r.text.lower()
                                else "evidence_collected"
                            ),
                            description=(r.text.strip().split("\n")[0][:160] or r.text[:160]),
                            event_time=t,
                            timezone="UTC",
                            source_ref=r.chunk_id,
                            evidence_ids=[evidence.evidence_id],
                            entity=meas["entity"] if meas else None,
                            parameter=meas["parameter"] if meas else None,
                            value=meas["value"] if meas else None,
                            unit=meas["unit"] if meas else None,
                        )
                    )
        # Detect conflicting timestamps (master §A): same time, different facts.
        by_time: Dict[int, List[TimelineEvent]] = {}
        for e in events:
            if e.event_time is not None:
                by_time.setdefault(e.event_time, []).append(e)
        conflicts: List[TimelineEvent] = []
        for _t, evs in by_time.items():
            if len(evs) < 2 or len({e.description for e in evs}) == 1:
                continue
            for e in evs:
                e.is_conflicting = True
                conflicts.append(e)
        timeline_events = sorted(
            events, key=lambda e: (e.event_time is None, e.event_time or 0)
        )
        return TimelineContract(
            timeline_events=timeline_events,
            conflicting_events=conflicts,
            missing_temporal_info=missing[:10],
        ).model_dump()
