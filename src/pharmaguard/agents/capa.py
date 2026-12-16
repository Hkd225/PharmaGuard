"""CAPARecommendationAgent — master §4 Agent 5.

Proposes containment/corrective/preventive CAPAs — always PROPOSED
(master §F, §6). Never approves or executes CAPA actions.
"""

from __future__ import annotations

from typing import Dict, List

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..domain.enums import CAPAActionType, ApprovalStatus
from ..domain.ids import new_id, sha256_of
from ..domain.models import CAPARecommendation, RootCauseHypothesis
from ..domain.models.sop import SOPReference
from ..storage.sqlite import get_evidence
from .base import Agent
from .common import extract_sop_refs


class CAPARecommendationInput(BaseModel):
    investigation_id: str
    hypotheses: List[RootCauseHypothesis] = Field(default_factory=list)
    responsible_role: str = "qa_investigator"
    evidence_sufficiency: str = "SUFFICIENT_EVIDENCE"
    insufficient_evidence: bool = False
    no_deviation_detected: bool = False
    missing_information: List[str] = Field(default_factory=list)


class CAPARecommendationContract(BaseModel):
    recommendations: List[CAPARecommendation] = Field(default_factory=list)
    note: str = ""


_EFFECTIVENESS_CHECK = {
    CAPAActionType.CONTAINMENT: "Verify containment effectiveness within 24h via MES/Batch records.",
    CAPAActionType.CORRECTIVE: "Verify corrected process parameters match SOP targets at next batch start.",
    CAPAActionType.PREVENTIVE: "Verify control measure installed and sampled before next production run.",
}

_VERIFICATION_METHOD = {
    CAPAActionType.CONTAINMENT: "Equipment/batch inspection records + incident status change to 'contained'.",
    CAPAActionType.CORRECTIVE: "Revised BMR/SOP snapshot + corrected parameter readings.",
    CAPAActionType.PREVENTIVE: "SOP update with new control + first production run observation.",
}


def _sop_references_from_evidence(
    session: Optional[Session], evidence_ids: List[str]
) -> List[SOPReference]:
    """SOP references derived from verified supporting evidence (master §F3).

    Never fabricates SOP clauses; when no relevant SOP text exists, the
    reference list stays empty and human procedural review is required.
    """
    if session is None:
        return []
    out: List[SOPReference] = []
    for eid in evidence_ids:
        ev = get_evidence(session, eid)
        if ev is None:
            continue
        for _sop_id in extract_sop_refs(ev.exact_quote):
            requirement = (ev.exact_quote or _sop_id)[:300]
            out.append(
                SOPReference(
                    reference_id=new_id("SOPR"),
                    sop_document_id=ev.document_id,
                    sop_version=ev.document_version,
                    section=ev.section,
                    requirement_text=requirement or _sop_id,
                    source_hash=sha256_of(
                        "|".join(
                            [
                                ev.document_id,
                                ev.document_version,
                                "",
                                ev.section or "",
                                requirement or _sop_id,
                            ]
                        )
                    ),
                    evidence_ids=[eid],
                )
            )
    return out


class CAPARecommendationAgent(Agent):
    name = "capa_recommendation_agent"
    output_type = "capa_proposals"

    def input_contract(self) -> type:
        return CAPARecommendationInput

    def output_contract(self) -> type:
        return CAPARecommendationContract

    def execute(
        self, input_data: CAPARecommendationInput, session: Optional[Session] = None
    ) -> Dict:
        gate_blocks = (
            input_data.insufficient_evidence
            or input_data.no_deviation_detected
            or input_data.evidence_sufficiency != "SUFFICIENT_EVIDENCE"
        )
        if gate_blocks:
            reason = (
                "NO_DEVIATION_DETECTED: no CAPA is proposed because no deviation was "
                "identified in the available evidence."
                if input_data.no_deviation_detected else
                "INSUFFICIENT_EVIDENCE: causal CAPA is withheld; "
                + ("missing: " + "; ".join(input_data.missing_information)
                   if input_data.missing_information else "evidence is not sufficient.")
            )
            return CAPARecommendationContract(
                recommendations=[],
                note=reason,
            ).model_dump()

        recommendations: List[CAPARecommendation] = []
        for h in input_data.hypotheses:
            base = {
                "investigation_id": input_data.investigation_id,
                "hypothesis_id": h.hypothesis_id,
                "supporting_evidence_ids": list(h.supporting_evidence_ids),
            }
            # F3 — complete provenance (master §F3): assumptions come from the
            # hypothesis; SOP references come from verified supporting evidence.
            assumptions = list(getattr(h, "assumptions", []) or [])
            sop_refs = _sop_references_from_evidence(session, h.supporting_evidence_ids)
            desc = h.description[:100]
            for action_type in (
                CAPAActionType.CONTAINMENT,
                CAPAActionType.CORRECTIVE,
                CAPAActionType.PREVENTIVE,
            ):
                recommendations.append(
                    CAPARecommendation(
                        capa_id=new_id("CAPA"),
                        action_type=action_type,
                        description=f"H{h.rank} — {action_type.value}: {desc}",
                        expected_outcome=f"Expected outcome of {action_type.value} action for H{h.rank}.",
                        risk_considerations=(
                            "Unapproved proposal — human review required before effect "
                            "(master §F, §6)."
                        ),
                        effectiveness_check=_EFFECTIVENESS_CHECK[action_type],
                        verification_method=_VERIFICATION_METHOD[action_type],
                        responsible_role=input_data.responsible_role,
                        approval_status=ApprovalStatus.PROPOSED,
                        assumptions=assumptions,
                        sop_references=sop_refs,
                        **base,
                    )
                )
        return CAPARecommendationContract(
            recommendations=recommendations,
            note=(
                "All recommendations are PROPOSED (master §F); "
                "human approval required (master §6)."
            ),
        ).model_dump()
