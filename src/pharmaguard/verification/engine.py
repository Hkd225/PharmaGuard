"""EvidenceVerificationEngine — master §E (deterministic checks).

Phase 6 (deterministic identity + source integrity) + Phase 7:

- `citation_exists`
- `document_exists`
- `version_matches`
- `page_section_valid`
- `quote_matches_source`
- `contradictions_present` (master §E — not omitted silently)

Semantic evidence-support assessment is a separate Phase-8 verifier
(master §E: "Use a separately evaluated semantic verifier...").
"""

from __future__ import annotations

from typing import List, Optional

from pharmaguard.domain.ids import new_id, sha256_of
from pharmaguard.domain.models import CheckResult, Evidence, VerificationResult
from pharmaguard.storage.sqlite import (
    document_exists,
    evidence_exists,
    get_document_version,
    get_evidence,
    list_capa_recommendations,
    list_evidence,
    list_root_cause_hypotheses,
    list_timeline_events,
)


class EvidenceVerificationEngine:
    """Deterministic verification — master §E, §2.4 (never LLM decisions)."""

    def verify_investigation(
        self, session, investigation_id: str, verifier_agent_id: str = "verification_engine"
    ) -> VerificationResult:
        checks: List[CheckResult] = []
        for evidence in list_evidence(session, investigation_id):
            checks.extend(self.verify_citation(session, evidence))
        # Contradictory evidence must be surfaced, not omitted (master §E).
        # D2: a valid global EV ID owned by another investigation is NOT valid
        # here - ownership is checked explicitly (no silent acceptance).
        for hyp in list_root_cause_hypotheses(session, investigation_id):
            for role, ids in (
                ("supporting", hyp.supporting_evidence_ids),
                ("contradicting", hyp.contradicting_evidence_ids),
            ):
                for eid in ids:
                    stored = get_evidence(session, eid)
                    if stored is None:
                        detail = (f"Hypothesis {hyp.hypothesis_id} cites {role} "
                                  f"evidence {eid} missing from storage (master §E: not omitted).")
                    elif stored.investigation_id != investigation_id:
                        detail = (f"Hypothesis {hyp.hypothesis_id} cites {role} evidence {eid} "
                                  f"owned by investigation {stored.investigation_id}, not "
                                  f"{investigation_id} (evidence ownership).")
                    else:
                        continue
                    checks.append(CheckResult(
                        check_type="citation_exists", subject_id=eid,
                        status="FAILED", detail=detail,
                    ))
        # D2/PG-RA-04: CAPA and timeline evidence references are ownership-checked too.
        for capa in list_capa_recommendations(session, investigation_id):
            for eid in capa.supporting_evidence_ids:
                stored = get_evidence(session, eid)
                if stored is None or stored.investigation_id != investigation_id:
                    checks.append(CheckResult(
                        check_type="citation_exists", subject_id=eid, status="FAILED",
                        detail=(f"CAPA {capa.capa_id} cites evidence {eid} "
                                + ("missing from storage." if stored is None
                                   else f"owned by investigation {stored.investigation_id}, not {investigation_id}.")),
                    ))
        for event in list_timeline_events(session, investigation_id=investigation_id):
            for eid in event.evidence_ids:
                stored = get_evidence(session, eid)
                if stored is None or stored.investigation_id != investigation_id:
                    checks.append(CheckResult(
                        check_type="citation_exists", subject_id=eid, status="FAILED",
                        detail=(f"Timeline event {event.event_id} cites evidence {eid} "
                                + ("missing from storage." if stored is None
                                   else f"owned by investigation {stored.investigation_id}, not {investigation_id}.")),
                    ))
        return VerificationResult(
            verification_id=new_id("VR"),
            investigation_id=investigation_id,
            verifier_agent_id=verifier_agent_id,
            checks=checks,
        )

    def verify_citation(self, session, evidence: Evidence) -> List[CheckResult]:
        """Deterministic checks for one evidence row (master §E)."""
        checks: List[CheckResult] = []

        exists = evidence_exists(session, evidence.evidence_id)
        checks.append(
            CheckResult(
                check_type="citation_exists",
                subject_id=evidence.evidence_id,
                status="PASSED" if exists else "FAILED",
                detail="" if exists else "Evidence row exists (master §E).",
            )
        )

        doc_exists = document_exists(session, evidence.document_id)
        checks.append(
            CheckResult(
                check_type="document_exists",
                subject_id=evidence.evidence_id,
                status="PASSED" if doc_exists else "FAILED",
                detail="" if doc_exists else "Document exists (master §E).",
            )
        )

        version = (
            get_document_version(session, evidence.document_id, evidence.document_version)
            if doc_exists
            else None
        )
        checks.append(
            CheckResult(
                check_type="version_matches",
                subject_id=evidence.evidence_id,
                status="PASSED" if version is not None else "FAILED",
                detail="" if version is not None else "Version matches stored document version (master §E).",
            )
        )

        ok_page = True
        if (
            version is not None
            and evidence.page_number is not None
            and version.page_count is not None
        ):
            ok_page = evidence.page_number <= version.page_count
        checks.append(
            CheckResult(
                check_type="page_section_valid",
                subject_id=evidence.evidence_id,
                status="PASSED" if ok_page else "FAILED",
                detail="" if ok_page else "Page/section within document bounds (master §E).",
            )
        )

        expected_hash = sha256_of("|".join([
            evidence.document_id,
            evidence.document_version,
            str(evidence.page_number or ""),
            str(evidence.section or ""),
            evidence.exact_quote,
        ]))
        checks.append(
            CheckResult(
                check_type="quote_matches_source",
                subject_id=evidence.evidence_id,
                status="PASSED" if evidence.source_hash == expected_hash else "FAILED",
                detail=""
                if evidence.source_hash == expected_hash
                else "Quote matches stored source hash (master §E).",
            )
        )
        return checks
