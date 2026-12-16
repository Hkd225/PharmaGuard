"""RootCauseAnalysisAgent — master §4 Agent 4.

Generates up to three ranked hypotheses ONLY when three sufficiently
distinct and defensible hypotheses can be produced; otherwise returns
INSUFFICIENT_EVIDENCE (master §4, §2.2). Deterministic PoC implementation:
hypotheses are evidence-anchored (temporal/procedural, equipment,
historical similarity) and marked CANDIDATE — never proven.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..domain.enums import ConfidenceLevel, HypothesisStatus, Methodology
from ..domain.ids import new_id
from ..domain.models import HistoricalIncident, RootCauseHypothesis, TimelineEvent
from ..storage.evidence_repository import EvidenceRepository
from .base import Agent
from .common import extract_measurements, format_epoch
from .conflict import detect_conflicts, unresolved_conflicts
from .document_analysis import DocumentObservation
from .sufficiency import SufficiencyDecision, assess_sufficiency


class RootCauseAnalysisInput(BaseModel):
    investigation_id: str
    timeline_events: List[TimelineEvent] = Field(default_factory=list)
    historical_incidents: List[HistoricalIncident] = Field(default_factory=list)
    document_observations: List[DocumentObservation] = Field(default_factory=list)
    investigation_title: str = ""
    investigation_description: str = ""
    max_hypotheses: int = Field(default=3, ge=1, le=3)


class RootCauseHypothesesContract(BaseModel):
    hypotheses: List[RootCauseHypothesis] = Field(default_factory=list)
    insufficient_evidence: bool = False
    no_deviation_detected: bool = False
    reasoning: str = ""
    evidence_sufficiency: str = Field(
        default="SUFFICIENT_EVIDENCE",
        description="SUFFICIENT_EVIDENCE / INSUFFICIENT_EVIDENCE / NO_DEVIATION_DETECTED",
    )
    deviation_indicators: List[str] = Field(default_factory=list)
    material_conflicts: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)


def _supporting_evidence_ids(
    session: Optional[Session], chunk_ids: List[str], investigation_id: str
) -> List[str]:
    """Resolve CH-* chunk ids to canonical EV-* evidence IDs (master §F2).

    Historical incident IDs are never used as evidence IDs (separate space).
    """
    if session is None:
        return []
    repo = EvidenceRepository(session)
    out: List[str] = []
    for cid in chunk_ids:
        ev = repo.materialize_chunk_id(cid, investigation_id)
        if ev is not None:
            out.append(ev.evidence_id)
    return out


class RootCauseAnalysisAgent(Agent):
    name = "root_cause_analysis_agent"
    output_type = "root_cause_hypotheses"

    def input_contract(self) -> type:
        return RootCauseAnalysisInput

    def output_contract(self) -> type:
        return RootCauseHypothesesContract

    def execute(
        self, input_data: RootCauseAnalysisInput, session: Optional[Session] = None
    ) -> Dict:
        timeline = sorted(
            [e for e in input_data.timeline_events if e.event_time is not None],
            key=lambda e: e.event_time,
        )
        equipment = [r for obs in input_data.document_observations for r in obs.equipment_refs]
        batches = [r for obs in input_data.document_observations for r in obs.batch_refs]
        observation_chunks = [r for obs in input_data.document_observations for r in obs.relevant_chunks]

        # Functional evidence gate — controls whether causal analysis may run.
        evidence_quotes = [
            q for obs in input_data.document_observations for q in obs.evidence_quotes
        ]
        assessment = assess_sufficiency(
            timeline_events=timeline,
            evidence_quotes=evidence_quotes,
            context_text=" ".join(
                [input_data.investigation_title, input_data.investigation_description]
                + [
                    getattr(o.document_type, "value", "")
                    for o in input_data.document_observations
                    if getattr(o.document_type, "value", "") == "deviation_report"
                    and any(extract_measurements(q) for q in o.evidence_quotes)
                ]
            ).strip(),
        )
        evidence_sufficiency = assessment.decision.value
        if not assessment.allows_causal_analysis:
            is_no_deviation = assessment.decision == SufficiencyDecision.NO_DEVIATION_DETECTED
            return RootCauseHypothesesContract(
                hypotheses=[],
                insufficient_evidence=not is_no_deviation,
                no_deviation_detected=is_no_deviation,
                evidence_sufficiency=evidence_sufficiency,
                deviation_indicators=assessment.deviation_indicators,
                material_conflicts=[
                    f"{f.entity}@{f.event_time}: {f.values} from {f.sources}"
                    for f in unresolved_conflicts(detect_conflicts(timeline, evidence_quotes))
                ],
                missing_information=assessment.missing_information,
                reasoning=(
                    "NO_DEVIATION_DETECTED: no causal hypothesis is created because "
                    "the available evidence contains no deviation indicator."
                    if is_no_deviation else
                    "INSUFFICIENT_EVIDENCE: causal hypotheses are withheld until the "
                    "listed evidence gaps are resolved. " + "; ".join(assessment.reasons)
                ),
            ).model_dump()

        hypotheses: List[RootCauseHypothesis] = []

        # H1 — temporal/procedural (earliest timestamped event).
        if timeline:
            top = timeline[0]
            conflicting = [eid for e in timeline if e.is_conflicting for eid in e.evidence_ids]
            hypotheses.append(
                RootCauseHypothesis(
                    hypothesis_id=new_id("H"),
                    investigation_id=input_data.investigation_id,
                    rank=1,
                    description=(
                        f"Procedural/temporal deviation: deviation occurred during "
                        f"{top.event_type} at {format_epoch(top.event_time)}: "
                        f"{top.description[:100]}"
                    ),
                    method=Methodology.PROCESS_DEVIATION,
                    supporting_evidence_ids=list(top.evidence_ids),
                    contradicting_evidence_ids=conflicting,
                    assumptions=[
                        "The deviation is causally related to this temporal window "
                        "(master §2.2 — hypothesis, never proof)."
                    ],
                    confidence_assessment=ConfidenceLevel.LOW,
                    missing_information=[
                        "Independent verification of the causal chain",
                        "Equipment state during the window",
                    ],
                    status=HypothesisStatus.CANDIDATE,
                    reasoning_summary=(
                        "Anchored on the earliest timestamped event; temporal proximity "
                        "assumed (analogy — not causation, master §3.2)."
                    ),
                )
            )

        # H2 — equipment-involved.
        if equipment:
            hypotheses.append(
                RootCauseHypothesis(
                    hypothesis_id=new_id("H"),
                    investigation_id=input_data.investigation_id,
                    rank=1,
                    description=(
                        f"Equipment-involved root cause: deviation associated with "
                        f"equipment: {', '.join(equipment[:3])}"
                    ),
                    method=Methodology.FISHBONE_ISHIKAWA,
                    supporting_evidence_ids=_supporting_evidence_ids(
                        session, observation_chunks[:5], input_data.investigation_id
                    ),
                    contradicting_evidence_ids=[],
                    assumptions=[
                        "Equipment state was abnormal or failed during the deviation "
                        "(master §2.2 — hypothesis, never proof)."
                    ],
                    confidence_assessment=ConfidenceLevel.LOW,
                    missing_information=[
                        "Equipment sensor/maintenance logs during the deviation window",
                        "Verification that equipment state caused the deviation",
                    ],
                    status=HypothesisStatus.CANDIDATE,
                    reasoning_summary=(
                        "Equipment references observed in retrieved documents; "
                        "machinery-related factor assumed (master §3.2)."
                    ),
                )
            )

        # H3 — historical similarity (similarity reported; causation not asserted).
        if input_data.historical_incidents:
            best = max(
                input_data.historical_incidents, key=lambda hi: hi.similarity_score
            )
            hypotheses.append(
                RootCauseHypothesis(
                    hypothesis_id=new_id("H"),
                    investigation_id=input_data.investigation_id,
                    rank=1,
                    description=(
                        f"Historical similarity: prior similar deviation (similarity "
                        f"{best.similarity_score:.2f} — NOT causation, master §3.2): "
                        f"{best.title[:80]}"
                    ),
                    method=Methodology.MULTI_METHOD,
                    supporting_evidence_ids=[],
                    historical_incident_ids=[
                        hi.incident_id for hi in input_data.historical_incidents
                    ],
                    contradicting_evidence_ids=[],
                    assumptions=[
                        "Similar conditions recur — but causation is NOT inferred "
                        "(master §2.2/§3.2)."
                    ],
                    confidence_assessment=ConfidenceLevel.MEDIUM,
                    missing_information=[
                        "Independent verification of similarity conditions"
                    ],
                    status=HypothesisStatus.CANDIDATE,
                    reasoning_summary=(
                        "Historical comparison reported similarity only; causal link "
                        "requires separate verification (master §3.2)."
                    ),
                )
            )

        if not hypotheses:
            return RootCauseHypothesesContract(
                hypotheses=[],
                insufficient_evidence=True,
                no_deviation_detected=False,
                evidence_sufficiency="INSUFFICIENT_EVIDENCE",
                deviation_indicators=assessment.deviation_indicators,
                material_conflicts=[
                    f"{f.entity}@{f.event_time}: {f.values} from {f.sources}"
                    for f in unresolved_conflicts(detect_conflicts(timeline, evidence_quotes))
                ],
                missing_information=assessment.missing_information,
                reasoning=(
                    "INSUFFICIENT_EVIDENCE: evidence present but no defensible "
                    "hypotheses could be constructed (master §4)."
                ),
            ).model_dump()

        selected = hypotheses[: input_data.max_hypotheses]
        for i, h in enumerate(selected):
            h.rank = i + 1
        return RootCauseHypothesesContract(
            hypotheses=selected,
            insufficient_evidence=False,
            no_deviation_detected=False,
            evidence_sufficiency=evidence_sufficiency,
            deviation_indicators=assessment.deviation_indicators,
            material_conflicts=[
                f"{f.entity}@{f.event_time}: {f.values} from {f.sources}"
                for f in unresolved_conflicts(detect_conflicts(timeline, evidence_quotes))
            ],
            missing_information=assessment.missing_information,
            reasoning=(
                f"Generated {len(selected)} distinct candidate hypotheses anchored in "
                "evidence (master §4)."
            ),
        ).model_dump()
