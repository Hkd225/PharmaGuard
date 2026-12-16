"""Unit tests — Investigation Agents (master §4, §5).

Deterministic PoC mode: `Settings(llm_provider="deterministic")` — no
network/LLM (master §7).
"""

from __future__ import annotations

import pytest

from pharmaguard.agents import (
    CAPARecommendationAgent,
    DocumentAnalysisAgent,
    HistoricalInvestigationAgent,
    ReportGenerationAgent,
    RootCauseAnalysisAgent,
    SOPConsistencyAgent,
    TimelineReconstructionAgent,
)
from pharmaguard.agents.document_analysis import DocumentObservation
from pharmaguard.domain.enums import (
    CAPAActionType,
    DocumentStatus,
    DocumentType,
    HypothesisStatus,
)
from pharmaguard.domain.ids import new_id, sha256_of
from pharmaguard.domain.models import (
    CAPARecommendation,
    Document,
    DocumentChunk,
    DocumentVersion,
    HistoricalIncident,
    RootCauseHypothesis,
    TimelineEvent,
)
from pharmaguard.domain.settings import Settings
from pharmaguard.storage.evidence_repository import EvidenceRepository
from pharmaguard.storage.sqlite import (
    get_evidence,
    get_historical_incident,
    list_historical_incidents,
    save_document,
    save_document_chunks,
    save_historical_incident,
)

DETERMINISTIC_SETTINGS = Settings(llm_provider="deterministic")


def _seed_document(
    session,
    doc_id: str = "DOC-1",
    name: str = "SOP-001.pdf",
    ver: str = "v1.0",
    dtype: DocumentType = DocumentType.SOP,
    approved: bool = False,
) -> Document:
    dv = DocumentVersion(
        document_id=doc_id,
        version=ver,
        status=DocumentStatus.APPROVED if approved else DocumentStatus.DRAFT,
        approved_by="qa@x.com" if approved else None,
        approved_at=1782000000 if approved else None,
        title=name,
        doc_type=dtype,
        source_path="D:/x",
        storage_path="D:/y",
        sha256=sha256_of(doc_id),
        byte_size=100,
    )
    doc = Document(
        document_id=doc_id,
        name=name,
        title=name,
        doc_type=dtype,
        owner_role="qa_investigator",
        versions=[dv],
    )
    save_document(session, doc)
    return doc


def _chunk(doc_id: str, ver: str, text: str, idx: int = 0, section=None) -> DocumentChunk:
    return DocumentChunk(
        chunk_id=new_id("CH"),
        document_id=doc_id,
        document_version=ver,
        section=section,
        chunk_index=idx,
        text=text,
        text_hash=sha256_of(text),
    )


class TestDocumentAnalysisAgent:
    def test_extracts_observations(self, db_session):
        _seed_document(db_session, "DOC-1", "SOP-001.pdf", "v1.0", DocumentType.SOP)
        save_document_chunks(db_session, [
            _chunk("DOC-1", "v1.0",
                   "Deviation observed at 2026-11-21 10:00:00 in EQ-01 during Batch B-42.")
        ])
        agent = DocumentAnalysisAgent(settings=DETERMINISTIC_SETTINGS)
        out = agent.run(
            {"investigation_id": "INV-1", "document_ids": ["DOC-1"]}, session=db_session
        )
        assert out.status == "completed"
        assert out.output_type == "document_analysis"
        obs = out.data["observations"][0]
        assert obs["document_id"] == "DOC-1"
        assert obs["document_version"] == "v1.0"
        assert obs["document_type"] == "sop"
        assert obs["equipment_refs"] == ["EQ-01"]
        assert obs["batch_refs"] == ["B-42"]
        assert len(obs["timestamps"]) == 1 and obs["timestamps"][0] > 0
        assert obs["relevant_chunks"] != []


class TestHistoricalInvestigationAgent:
    def test_retrieves_similar_incidents(self, db_session):
        _seed_document(db_session, "DOC-OLD", "deviation_report_old.pdf", "v1.0", DocumentType.DEVIATION_REPORT)
        save_document_chunks(db_session, [
            _chunk("DOC-OLD", "v1.0",
                   "Deviation D-OLD: shortfall during Campaign X on 2026-01-05; EQ-01 idle 30 min.")
        ])
        agent = HistoricalInvestigationAgent(settings=DETERMINISTIC_SETTINGS)
        out = agent.run(
            {"investigation_id": "INV-9", "query_terms": ["deviation", "campaign"]},
            session=db_session,
        )
        assert out.status == "completed"
        assert out.output_type == "historical_comparison"
        assert out.data["incidents"] != []
        hi = out.data["incidents"][0]
        assert 0.0 <= hi["similarity_score"] <= 1.0
        # Similarity reported; causation is NEVER inferred (master §3.2).
        assert "NOT causation" in hi["similarity_note"]


class TestTimelineReconstructionAgent:
    def test_timeline_from_chunks(self, db_session):
        _seed_document(db_session, "DOC-1", "SOP-001.pdf", "v1.0", DocumentType.SOP)
        save_document_chunks(db_session, [
            _chunk("DOC-1", "v1.0", "Observed deviation at 2026-11-21 10:00:00.", idx=0),
            _chunk("DOC-1", "v1.0", "Alarm raised at 2026-11-21 10:15:00.", idx=1),
        ])
        agent = TimelineReconstructionAgent(settings=DETERMINISTIC_SETTINGS)
        out = agent.run(
            {"investigation_id": "INV-1", "document_ids": ["DOC-1"]}, session=db_session
        )
        assert out.status == "completed"
        events = out.data["timeline_events"]
        assert len(events) == 2
        times = [e["event_time"] for e in events]
        assert times == sorted(times)

    def test_conflicting_timestamps_flagged(self, db_session):
        _seed_document(db_session, "DOC-1", "SOP-001.pdf", "v1.0", DocumentType.SOP)
        save_document_chunks(db_session, [
            _chunk("DOC-1", "v1.0", "First report at 2026-11-21 10:00:00.", idx=0),
            _chunk("DOC-1", "v1.0", "Second report at 2026-11-21 10:00:00 — different text.", idx=1),
        ])
        agent = TimelineReconstructionAgent(settings=DETERMINISTIC_SETTINGS)
        out = agent.run(
            {"investigation_id": "INV-1", "document_ids": ["DOC-1"]}, session=db_session
        )
        assert out.status == "completed"
        conflicts = out.data["conflicting_events"]
        assert conflicts != []
        assert all(e["is_conflicting"] for e in conflicts)


class TestRootCauseAnalysisAgent:
    def _input(self, evidence_id: str) -> dict:
        """Evidence-grounded input — ``evidence_id`` must be a canonical EV-* ID."""
        return {
            "investigation_id": "INV-1",
            "timeline_events": [
                TimelineEvent(
                    event_id="TEV-1",
                    investigation_id="INV-1",
                    event_time=1782000000,
                    event_type="deviation_observed",
                    description="Deviation observed during Campaign C42.",
                    evidence_ids=[evidence_id],
                    # F6: measured observation (master §F6 — batch IDs alone
                    # are not sufficient for a hypothesis).
                    entity="T-101",
                    parameter="temperature",
                    value=26.1,
                    unit="C",
                )
            ],
            "document_observations": [
                DocumentObservation(
                    document_id="DOC-1",
                    document_version="v1.0",
                    document_type=DocumentType.SOP,
                    equipment_refs=["EQ-01"],
                    batch_refs=["B-42"],
                    relevant_chunks=["CH-1"],
                )
            ],
            "historical_incidents": [
                HistoricalIncident(
                    incident_id="HI-1",
                    investigation_id="INV-0",
                    title="Similar past deviation",
                    summary="S",
                    similarity_score=0.6,
                )
            ],
        }

    def test_insufficient_when_no_evidence(self, db_session):
        agent = RootCauseAnalysisAgent(settings=DETERMINISTIC_SETTINGS)
        out = agent.run({"investigation_id": "INV-1"}, session=db_session)
        assert out.status == "completed"
        assert out.data["insufficient_evidence"] is True
        assert out.data["hypotheses"] == []

    def test_generates_up_to_three_candidates(self, db_session):
        # F6: a CH-* id is provenance only — create a real source chunk with
        # document/version provenance, then materialize a canonical EV-* record
        # through the production repository path before generating candidates.
        _seed_document(db_session, "DOC-1", "DEV-001.pdf", "v1.0", DocumentType.SOP)
        text = "Deviation observed at 2026-11-21 10:00:00; T-101 reported 26.1C."
        save_document_chunks(db_session, [
            DocumentChunk(
                chunk_id="CH-1", document_id="DOC-1", document_version="v1.0",
                section=None, chunk_index=0, text=text, text_hash=sha256_of(text),
            )
        ])
        evidence = EvidenceRepository(db_session).materialize_chunk_id("CH-1", "INV-1")
        assert evidence is not None, "CH-1 must materialize into canonical Evidence"
        assert evidence.evidence_id.startswith("EV-")
        persisted = get_evidence(db_session, evidence.evidence_id)
        assert persisted is not None
        assert persisted.investigation_id == "INV-1"
        assert persisted.document_id == "DOC-1"
        assert persisted.document_version == "v1.0"

        agent = RootCauseAnalysisAgent(settings=DETERMINISTIC_SETTINGS)
        out = agent.run(self._input(evidence.evidence_id), session=db_session)
        assert out.status == "completed"
        hyp = out.data["hypotheses"]
        assert 1 <= len(hyp) <= 3
        for i, h in enumerate(hyp):
            assert h["rank"] == i + 1
            assert h["status"] == "candidate"
            assert h["confidence_assessment"]
            if h["historical_incident_ids"]:
                # Historical hypothesis: separate identity space — never
                # promoted to direct supporting evidence (no fabricated EV).
                assert h["supporting_evidence_ids"] == []
            else:
                # Evidence-grounded hypothesis: every EV ID must resolve and
                # carry the same provenance as the materialized source.
                assert h["supporting_evidence_ids"], h["description"]
                seen = set()
                for eid in h["supporting_evidence_ids"]:
                    assert eid.startswith("EV-")
                    assert eid not in seen
                    seen.add(eid)
                    resolved = get_evidence(db_session, eid)
                    assert resolved is not None
                    assert resolved.investigation_id == "INV-1"
                    assert resolved.document_id == "DOC-1"
                    assert resolved.document_version == "v1.0"


class TestCAPARecommendationAgent:
    def test_generates_proposed_recommendations(self, db_session):
        agent = CAPARecommendationAgent(settings=DETERMINISTIC_SETTINGS)
        hyps = [
            RootCauseHypothesis(
                hypothesis_id="H-1",
                investigation_id="INV-1",
                rank=1,
                description="Procedural deviation during Campaign C42.",
                supporting_evidence_ids=["CH-1"],
            )
        ]
        out = agent.run({"investigation_id": "INV-1", "hypotheses": hyps}, session=db_session)
        assert out.status == "completed"
        recs = out.data["recommendations"]
        assert len(recs) == 3
        assert {r["action_type"] for r in recs} == {"containment", "corrective", "preventive"}
        for r in recs:
            assert r["approval_status"] == "proposed"
            assert r["hypothesis_id"] == "H-1"
            assert r["supporting_evidence_ids"] == ["CH-1"]


class TestSOPConsistencyAgent:
    def test_consistent_status(self, db_session):
        _seed_document(db_session, "DOC-SOP", "SOP-001.pdf", "v1.0", DocumentType.SOP, approved=True)
        save_document_chunks(db_session, [
            _chunk("DOC-SOP", "v1.0", "Before filling, verify valve open and check batch parameters.")
        ])
        agent = SOPConsistencyAgent(settings=DETERMINISTIC_SETTINGS)
        rec = CAPARecommendation(
            capa_id="CAPA-1",
            hypothesis_id="H-1",
            action_type=CAPAActionType.CONTAINMENT,
            description="Verify valve open and check batch parameters before filling.",
            supporting_evidence_ids=["CH-1"],
        )
        out = agent.run({"investigation_id": "INV-1", "recommendations": [rec]}, session=db_session)
        assert out.status == "completed"
        assert out.data["status"] == "consistent"
        assert out.data["sop_references"] != []

    def test_insufficient_information_without_recommendations(self, db_session):
        agent = SOPConsistencyAgent(settings=DETERMINISTIC_SETTINGS)
        out = agent.run({"investigation_id": "INV-1", "recommendations": []}, session=db_session)
        assert out.status == "completed"
        assert out.data["status"] == "insufficient_information"


class TestReportGenerationAgent:
    def test_generates_report(self, db_session):
        agent = ReportGenerationAgent(settings=DETERMINISTIC_SETTINGS)
        out = agent.run(
            {
                "investigation_id": "INV-1",
                "investigation_description": "Deviation during Campaign C42.",
                "timeline_events": [
                    TimelineEvent(
                        event_id="TEV-1",
                        investigation_id="INV-1",
                        event_time=1782000000,
                        event_type="deviation_observed",
                        description="Deviation observed.",
                        evidence_ids=["CH-1"],
                    )
                ],
                "hypotheses": [
                    RootCauseHypothesis(
                        hypothesis_id="H-1",
                        investigation_id="INV-1",
                        rank=1,
                        description="Procedural deviation.",
                        supporting_evidence_ids=["CH-1"],
                    )
                ],
                "unresolved_questions": ["Root cause of temperature spike?"],
            },
            session=db_session,
        )
        assert out.status == "completed"
        assert out.output_type == "report"
        report = out.data["report"]
        assert report["investigation_id"] == "INV-1"
        assert report["status"] == "draft"
        assert "# PharmaGuard AI — Investigation Report" in report["content"]
        assert "Root Cause" in report["content"]


class TestHistoricalIncidentStorage:
    def test_save_and_get_historical_incident(self, db_session):
        hi = HistoricalIncident(
            incident_id="HI-1",
            investigation_id="INV-0",
            title="Similar deviation",
            summary="Summary text",
            similarity_score=0.6,
        )
        save_historical_incident(db_session, hi)
        got = get_historical_incident(db_session, "HI-1")
        assert got is not None and got.similarity_score == pytest.approx(0.6)
        listed = list_historical_incidents(db_session, investigation_id="INV-0")
        assert [h.incident_id for h in listed] == ["HI-1"]
        assert list_historical_incidents(db_session, investigation_id="INV-MISSING") == []
