"""Unit tests — domain models (master §6).

Assertions target the invariants that later phases rely on:
- GMP version patterns + deterministic derived identity (§2.4).
- Evidence quotes + derived source hashes (§2.1).
- Approval only via humans (§2.5/§9.1).
- Typed contracts between agents (§4).
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from pharmaguard.domain.contracts import AgentOutput, RetrievalResult
from pharmaguard.domain.enums import (
    ActorType,
    ApprovalAction,
    ApprovalStatus,
    CAPAActionType,
    ConfidenceLevel,
    EvidenceStatus,
    ExtractionMethod,
    HypothesisStatus,
    InvestigationStatus,
    ReportStatus,
    RoleName,
)
from pharmaguard.domain.ids import new_id, sha256_of, version_sort_key
from pharmaguard.domain.models import (
    AuditEvent,
    Batch,
    CAPARecommendation,
    CheckResult,
    Deviation,
    Document,
    DocumentChunk,
    DocumentVersion,
    Equipment,
    Evidence,
    HistoricalIncident,
    HumanReview,
    Investigation,
    InvestigationReport,
    RootCauseHypothesis,
    SOPReference,
    TimelineEvent,
    VerificationResult,
)


def _doc_version_payload(**over) -> dict:
    payload = {
        "document_id": "DOC-1",
        "version": "v1.0",
        "title": "Test SOP",
        "doc_type": "sop",
        "source_path": "D:/pharmaguard-ai/data/original_documents/sop_v1.pdf",
        "storage_path": "D:/pharmaguard-ai/data/original_documents/sop_v1.pdf",
        "sha256": sha256_of("sop.pdf"),
        "byte_size": 1234,
    }
    payload.update(over)
    return payload


class TestIdsAndVersionSort:
    def test_new_id_format_and_uniqueness(self):
        a, b = new_id("DOC"), new_id("DOC")
        assert a.startswith("DOC-") and b.startswith("DOC-")
        assert len(a) == len("DOC-") + 12 and a != b

    def test_version_sort_key(self):
        assert version_sort_key("v1.2") < version_sort_key("v1.10")
        assert version_sort_key("v2") > version_sort_key("v1.9")

    def test_sha256_of_is_deterministic(self):
        assert sha256_of("abc") == sha256_of("abc")
        assert len(sha256_of("abc")) == 64


class TestDocumentModels:
    def test_document_version_requires_gmp_pattern(self):
        with pytest.raises(ValidationError):
            DocumentVersion(**_doc_version_payload(version="1.0"))

    def test_document_version_sha_normalized_lowercase(self):
        v = DocumentVersion(**_doc_version_payload(sha256=sha256_of("x").upper()))
        assert v.sha256 == v.sha256.lower()

    def test_document_version_bad_sha_rejected(self):
        with pytest.raises(ValidationError):
            DocumentVersion(**_doc_version_payload(sha256="xyz"))

    def test_approved_version_requires_approved_by(self):
        with pytest.raises(ValidationError):
            DocumentVersion(**_doc_version_payload(status="approved"))
        v = DocumentVersion(
            **_doc_version_payload(status="approved", approved_by="qa@x.com", approved_at=123)
        )
        assert v.approved_by == "qa@x.com"
        assert v.approved_at == 123

    def test_document_is_authoritative_sop_false_by_default(self):
        d = Document(
            document_id="DOC-2",
            name="sop.pdf",
            title="SOP v1",
            doc_type="sop",
            owner_role=RoleName.QA_REVIEWER.value,
            versions=[DocumentVersion(**_doc_version_payload())],
        )
        # Master §8: never treat a newly uploaded document as an authoritative SOP.
        assert d.is_authoritative_sop is False

    def test_document_is_authoritative_sop_true_when_approved(self):
        dv = DocumentVersion(
            **_doc_version_payload(status="approved", approved_by="qa@x.com", approved_at=123)
        )
        d = Document(
            document_id="DOC-3", name="sop.pdf", title="SOP v1", doc_type="sop",
            owner_role="qa_reviewer", versions=[dv],
        )
        assert d.approved_version is dv
        assert d.is_authoritative_sop is True

    def test_document_duplicate_versions_rejected(self):
        with pytest.raises(ValidationError):
            Document(
                document_id="DOC-4", name="a.pdf", title="A", doc_type="other",
                owner_role="qa_investigator",
                versions=[
                    DocumentVersion(**_doc_version_payload()),
                    DocumentVersion(**_doc_version_payload(document_id="DOC-4")),
                ],
            )


class TestEvidence:
    QUOTE = "Deviation observed during Campaign C42 at 11:23 UTC."

    def _payload(self, **over) -> dict:
        payload = {
            "evidence_id": "EV-1",
            "investigation_id": "INV-1",
            "document_id": "DOC-1",
            "document_version": "v1.0",
            "page_number": 3,
            "section": "4.2.1",
            "exact_quote": self.QUOTE,
            "timestamp": 1782000000,
        }
        payload.update(over)
        return payload

    def test_source_hash_derived_when_missing(self):
        e = Evidence(**self._payload())
        expected = sha256_of("|".join(["DOC-1", "v1.0", "3", "4.2.1", self.QUOTE]))
        assert e.source_hash == expected

    def test_source_hash_mismatch_rejected(self):
        with pytest.raises(ValidationError):
            Evidence(**self._payload(source_hash="0" * 64))

    def test_empty_quote_rejected(self):
        with pytest.raises(ValidationError):
            Evidence(**self._payload(exact_quote="   "))

    def test_defaults(self):
        e = Evidence(**self._payload())
        assert e.verification_status == EvidenceStatus.PENDING
        assert e.extraction_method == ExtractionMethod.PDF_TEXT
        assert e.cited_by == []

    def test_confidence_and_support_typed(self):
        e = Evidence(**self._payload(confidence=ConfidenceLevel.HIGH, support="supporting"))
        assert e.confidence == ConfidenceLevel.HIGH


class TestDocumentChunk:
    def test_text_hash_checked(self):
        with pytest.raises(ValidationError):
            DocumentChunk(
                chunk_id="CH-1", document_id="DOC-1", document_version="v1.0",
                chunk_index=0, text="hello world", text_hash="0" * 64,
            )

    def test_valid_chunk_ok(self):
        c = DocumentChunk(
            chunk_id="CH-1", document_id="DOC-1", document_version="v1.0",
            chunk_index=0, text="hello world", text_hash=sha256_of("hello world"),
        )
        assert c.vector_id is None


class TestAgentOutput:
    def test_data_hash_matches_canonical_json(self):
        data = {"hypotheses": [{"id": "H-1", "desc": "equipment fault"}], "count": 1}
        out = AgentOutput.from_agent("root_cause_agent", "root_cause_hypotheses", data)
        assert out.status == "completed"
        assert out.validator == "pydantic_schema"
        # Determinism (master §2.4): same data → same hash
        out2 = AgentOutput.from_agent("root_cause_agent", "root_cause_hypotheses", data)
        assert out.data_hash == out2.data_hash

    def test_tampered_data_hash_rejected(self):
        out = AgentOutput.from_agent("x", "timeline", {"a": 1})
        tampered = out.model_copy(update={"data": {"a": 2}})
        with pytest.raises(ValidationError):
            AgentOutput.model_validate(tampered.model_dump())


class TestRetrievalResult:
    def test_construct(self):
        r = RetrievalResult(
            query_id="Q-1",
            document_id="DOC-1",
            document_version="v1.0",
            text="some chunk text",
            retrieval_mode="rrf",
            bm25_score=0.5,
            rrf_score=0.02,
            evidence_ids=["EV-1"],
        )
        assert r.valid is True
        assert r.page_number is None and r.vector_score is None


class TestRootCauseHypothesis:
    def _payload(self, **over) -> dict:
        payload = {
            "hypothesis_id": "H-1",
            "investigation_id": "INV-1",
            "rank": 1,
            "description": "Residual moisture above spec at filling due to blocked valve 4",
            "supporting_evidence_ids": ["EV-1", "EV-2"],
            "contradicting_evidence_ids": ["EV-3"],
            "assumptions": ["Valve installed 2 days before deviation"],
        }
        payload.update(over)
        return payload

    def test_defaults_candidate_insufficient(self):
        h = RootCauseHypothesis(**self._payload())
        assert h.status == HypothesisStatus.CANDIDATE
        assert h.confidence_assessment == ConfidenceLevel.INSUFFICIENT

    def test_rank_bounds(self):
        with pytest.raises(ValidationError):
            RootCauseHypothesis(**self._payload(rank=0))
        with pytest.raises(ValidationError):
            RootCauseHypothesis(**self._payload(rank=4))


class TestSOPReference:
    def test_source_hash_derived(self):
        expected = sha256_of("|".join([
            "DOC-1", "v1.0", "3.4", "",
            "Valve must be verified open before fill.",
        ]))
        ref = SOPReference(
            reference_id="SOPREF-1",
            sop_document_id="DOC-1",
            sop_version="v1.0",
            clause_number="3.4",
            requirement_text="Valve must be verified open before fill.",
            source_hash=expected,
        )
        assert ref.source_hash == expected

    def test_mismatch_rejected(self):
        with pytest.raises(ValidationError):
            SOPReference(
                reference_id="SOPREF-1", sop_document_id="DOC-1", sop_version="v1.0",
                clause_number="3.4", requirement_text="Valve must be verified open before fill.",
                source_hash="0" * 64,
            )


class TestCAPARecommendation:
    def test_proposal_defaults_to_proposed(self):
        capa = CAPARecommendation(
            capa_id="CAPA-1", hypothesis_id="H-1",
            action_type=CAPAActionType.CONTAINMENT, description="Reject batch C42",
        )
        assert capa.approval_status == ApprovalStatus.PROPOSED
        assert capa.approval_status is not ApprovalStatus.APPROVED


class TestVerificationResult:
    def test_all_passed_computed(self):
        r = VerificationResult(
            verification_id="VR-1", investigation_id="INV-1",
            verifier_agent_id="verification_engine",
            checks=[CheckResult(check_type="citation_exists", subject_id="H-1", status="PASSED")],
        )
        assert r.all_passed is True

    def test_failed_check_breaks_all_passed(self):
        r = VerificationResult(
            verification_id="VR-1", investigation_id="INV-1",
            verifier_agent_id="verification_engine",
            checks=[CheckResult(check_type="quote_matches_source", subject_id="H-1", status="FAILED")],
        )
        assert r.all_passed is False


class TestInvestigation:
    def test_default_status_created(self):
        inv = Investigation(investigation_id="INV-1", title="T", description="D")
        assert inv.status == InvestigationStatus.CREATED
        assert inv.priority == 3

    def test_priority_bounds(self):
        with pytest.raises(ValidationError):
            Investigation(investigation_id="INV-1", title="T", description="D", priority=9)

    def test_terminal_states(self):
        # Master §5: APPROVED → CLOSED (§5.14); REJECTED is terminal (§5).
        for st in (InvestigationStatus.REJECTED, InvestigationStatus.CLOSED,
                   InvestigationStatus.ABORTED, InvestigationStatus.INSUFFICIENT_EVIDENCE,
                   InvestigationStatus.VERIFICATION_FAILED):
            assert st.is_terminal
        assert not InvestigationStatus.HUMAN_REVIEW.is_terminal
        assert not InvestigationStatus.ROOT_CAUSE_ANALYSIS.is_terminal
        assert not InvestigationStatus.APPROVED.is_terminal

    def test_agent_outputs_roundtrip_through_json(self):
        out = AgentOutput.from_agent("a1", "report", {"x": 1})
        inv = Investigation(investigation_id="INV-1", title="T", description="D",
                            agent_outputs=[out])
        assert inv.agent_outputs[0].agent_id == "a1"
        assert inv.agent_outputs[0].output_type == "report"


class TestHumanReview:
    def test_defaults(self):
        r = HumanReview(
            review_id="REV-1", investigation_id="INV-1",
            actor_id="qa-investigator@company.local", role=RoleName.QA_INVESTIGATOR,
            action=ApprovalAction.APPROVE, notes="LGTM", timestamp=1782000000,
        )
        assert r.actor_type == ActorType.HUMAN


class TestAuditEvent:
    def test_fields(self):
        e = AuditEvent(
            event_id="EVT-1", actor_id="agent-x",
            action="investigation_created", entity_type="investigation",
            entity_id="INV-1", event_type="created",
        )
        assert e.actor_type == ActorType.AGENT
        assert e.timestamp > 0


class TestMiscModels:
    def test_timeline_event(self):
        ev = TimelineEvent(event_id="TE-1", investigation_id="INV-1",
                           description="Deviation observed.", event_time=1782000000)
        assert ev.event_type == "evidence_collected" and not ev.is_conflicting

    def test_historical_incident_similarity_not_causation(self):
        hi = HistoricalIncident(
            incident_id="HI-1", investigation_id="INV-0", title="Similar past deviation",
            summary="Same equipment + process overlap.", similarity_score=0.7,
        )
        assert hi.root_cause is None

    def test_batch_and_equipment(self):
        b = Batch(batch_id="B-1", batch_number="B-42")
        e = Equipment(equipment_id="EQ-1", equipment_number="FILL-03", equipment_type="filler")
        assert b.status == "active" and e.status == "operational"

    def test_deviation(self):
        d = Deviation(
            deviation_id="DEV-1", investigation_id="INV-1", severity=4,
            description="Deviation during Campaign C42.",
        )
        assert d.status == "reported"

    def test_report_status_draft(self):
        r = InvestigationReport(report_id="RPT-1", investigation_id="INV-1",
                                content="# Report\nAll good.")
        assert r.status == ReportStatus.DRAFT
        assert r.content_hash == sha256_of("# Report\nAll good.")
