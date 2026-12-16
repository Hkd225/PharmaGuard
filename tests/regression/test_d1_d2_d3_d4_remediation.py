"""Regression for D1-D4 found by the hy4-flash-free adversarial audit."""
from __future__ import annotations

from fastapi.testclient import TestClient

from pharmaguard.agents.common import extract_timestamps
from pharmaguard.agents.conflict import detect_conflicts, unresolved_conflicts
from pharmaguard.agents.sufficiency import SufficiencyDecision, assess_sufficiency
from pharmaguard.domain.enums import DocumentStatus, DocumentType
from pharmaguard.domain.ids import sha256_of
from pharmaguard.domain.models import Document, DocumentChunk, DocumentVersion
from pharmaguard.domain.models.rct import RootCauseHypothesis
from pharmaguard.domain.models.timeline import TimelineEvent
from pharmaguard.storage.evidence_repository import EvidenceRepository
from pharmaguard.storage.sqlite import (
    save_document, save_document_chunks, save_root_cause_hypothesis,
)
from pharmaguard.verification.engine import EvidenceVerificationEngine

T1 = extract_timestamps("2026-11-02 10:05:00")[0]
T2 = extract_timestamps("2026-11-02 11:05:00")[0]


def ev(value, source, when=T1, entity="T-101", unit="C"):
    return TimelineEvent(
        event_id=f"TEV-{source}-{when}-{value}", investigation_id="INV-B",
        description=f"{entity} reported {value} {unit}", event_time=when,
        source_ref=source, entity=entity, parameter="temperature", value=value,
        unit=unit, evidence_ids=[f"EV-{source}"],
    )


# ---------------------------------------------------------------- D1
def test_d1_unrelated_correction_does_not_resolve():
    findings = detect_conflicts([ev(8.2, "CH-A"), ev(9.4, "CH-B")],
                                ["SOP-003 document was corrected in revision v3"])
    assert findings
    assert findings[0].resolved is False
    assert unresolved_conflicts(findings)


def test_d1_related_correction_resolves_that_finding():
    findings = detect_conflicts(
        [ev(8.2, "CH-A"), ev(9.4, "CH-B")],
        ["Sensor T-101 reading 9.4 C was corrected: superseded by the recalibrated value."],
    )
    assert findings[0].resolved is True


def test_d1_correction_resolves_only_one_of_two_conflicts():
    findings = detect_conflicts(
        [ev(8.2, "CH-A"), ev(9.4, "CH-B"),
         ev(20.0, "CH-C", when=T2, entity="T-202"), ev(21.0, "CH-D", when=T2, entity="T-202")],
        ["Sensor T-101 reading was corrected after recalibration."],
    )
    by_entity = {f.entity: f for f in findings}
    assert by_entity["T-101"].resolved is True
    assert by_entity["T-202"].resolved is False


def test_d1_gate_not_flipped_by_unrelated_correction():
    text = ("Deviation: T-101 reported 8.2 C at 2026-11-02 10:05:00; limit 8.0 C. "
            "Readings disagree: 8.2 C and 9.4 C.")
    base = assess_sufficiency([ev(8.2, "CH-A"), ev(9.4, "CH-B")], [text])
    with_sop = assess_sufficiency([ev(8.2, "CH-A"), ev(9.4, "CH-B")],
                                  [text + " SOP-003 document was corrected in revision v3"])
    assert base.decision == SufficiencyDecision.INSUFFICIENT_EVIDENCE
    assert with_sop.decision == base.decision


# ---------------------------------------------------------------- D3
def test_d3_single_source_two_values_is_unresolved():
    findings = detect_conflicts([ev(8.2, "CH-A"), ev(9.4, "CH-A")])
    assert unresolved_conflicts(findings)


def test_d3_different_timestamps_are_not_a_conflict():
    findings = detect_conflicts([ev(8.2, "CH-A", T1), ev(9.4, "CH-A", T2)])
    assert not unresolved_conflicts(findings)


def test_d3_different_sensors_are_not_a_conflict():
    findings = detect_conflicts([ev(8.2, "CH-A", entity="T-101"), ev(9.4, "CH-B", entity="T-102")])
    assert not unresolved_conflicts(findings)


# ---------------------------------------------------------------- D2
def _seed_doc(session, doc_id="DOC-A", version="v1.0", text="Deviation T-101 28.4 C", chunk_id="CH-A"):
    dv = DocumentVersion(
        document_id=doc_id, version=version, status=DocumentStatus.DRAFT, title="Synthetic",
        doc_type=DocumentType.DEVIATION_REPORT, source_path="synthetic/a.pdf",
        storage_path="synthetic/a.pdf", sha256=sha256_of(text), byte_size=len(text),
    )
    save_document(session, Document(
        document_id=doc_id, name="a.pdf", title="Synthetic", doc_type=DocumentType.DEVIATION_REPORT,
        owner_role="qa_investigator", versions=[dv], status=DocumentStatus.DRAFT,
    ))
    save_document_chunks(session, [DocumentChunk(
        chunk_id=chunk_id, document_id=doc_id, document_version=version, chunk_index=0,
        text=text, text_hash=sha256_of(text),
    )])


def test_d2_cross_investigation_evidence_fails_verification(db_session):
    _seed_doc(db_session)
    evidence = EvidenceRepository(db_session).materialize_chunk_id("CH-A", "INV-A")
    assert evidence is not None
    save_root_cause_hypothesis(db_session, RootCauseHypothesis(
        hypothesis_id="H-CROSS", investigation_id="INV-B", rank=1,
        description="Hypothesis in INV-B citing INV-A evidence",
        contradicting_evidence_ids=[evidence.evidence_id],
    ))
    result = EvidenceVerificationEngine().verify_investigation(db_session, "INV-B")
    failed = [c for c in result.checks
              if c.subject_id == evidence.evidence_id and c.status == "FAILED"]
    assert failed, "cross-investigation evidence must not be silently accepted"
    assert "owned by investigation" in failed[0].detail


def test_d2_scoped_exists_endpoint(db_session):
    _seed_doc(db_session)
    evidence = EvidenceRepository(db_session).materialize_chunk_id("CH-A", "INV-A")
    db_session.commit()  # the API uses its own connection
    with TestClient(__import__("pharmaguard.main", fromlist=["app"]).app) as client:
        own = client.get("/evidence/exists", params={
            "evidence_id": evidence.evidence_id, "investigation_id": "INV-A"})
        other = client.get("/evidence/exists", params={
            "evidence_id": evidence.evidence_id, "investigation_id": "INV-B"})
    assert own.status_code == 200 and own.json()["exists"] is True
    assert other.status_code == 200 and other.json()["exists"] is False


# ---------------------------------------------------------------- D4
def test_d4_request_imported_and_openapi_builds():
    from pharmaguard import main as main_module

    assert hasattr(main_module, "Request")
    with TestClient(main_module.app) as client:
        schema = client.get("/openapi.json")
    assert schema.status_code == 200
    assert "/auth/oidc/login" in schema.text


# ---------------------------------------------------------------- PG-RA-01..04
def test_pg_ra_01_entity_is_token_matched():
    findings = detect_conflicts(
        [ev(8.2, "CH-A"), ev(9.4, "CH-B")],
        ["Sensor T-1010 reading was corrected in revision v3."],
    )
    assert findings[0].resolved is False
    assert unresolved_conflicts(findings)


def test_pg_ra_02_numeric_value_is_token_matched():
    findings = detect_conflicts(
        [ev(8.2, "CH-A"), ev(9.4, "CH-B")],
        ["Sensor T-905 reading 19.4 C was corrected."],
    )
    assert findings[0].resolved is False
    assert unresolved_conflicts(findings)


def test_pg_ra_03_gate_not_flipped_by_similar_ids():
    text = ("Deviation report: readings disagree. T-101 reported 8.2 C and 9.4 C at "
            "2026-11-02 10:05:00. Sensor T-1010 reading was corrected in revision v3.")
    result = assess_sufficiency([ev(8.2, "CH-A"), ev(9.4, "CH-B")], [text])
    assert result.decision == SufficiencyDecision.INSUFFICIENT_EVIDENCE


def test_pg_ra_04_capa_and_timeline_ownership(db_session):
    from pharmaguard.domain.models import CAPARecommendation, TimelineEvent
    from pharmaguard.storage.sqlite import save_capa_recommendation, save_timeline_event

    _seed_doc(db_session)
    evidence = EvidenceRepository(db_session).materialize_chunk_id("CH-A", "INV-A")

    save_capa_recommendation(db_session, CAPARecommendation(
        capa_id="CAPA-CROSS", investigation_id="INV-C", hypothesis_id="H-CROSS",
        action_type="corrective", description="Cross-investigation CAPA",
        expected_outcome="x", risk_considerations="x", effectiveness_check="x",
        verification_method="x", responsible_role="qa_investigator",
        approval_status="proposed",
        supporting_evidence_ids=[evidence.evidence_id],
    ))
    save_timeline_event(db_session, TimelineEvent(
        event_id="TEV-CROSS", investigation_id="INV-D",
        description="Cross-investigation timeline event",
        evidence_ids=[evidence.evidence_id],
    ))
    engine = EvidenceVerificationEngine()
    capa_result = engine.verify_investigation(db_session, "INV-C")
    timeline_result = engine.verify_investigation(db_session, "INV-D")
    assert any(c.subject_id == evidence.evidence_id and c.status == "FAILED"
               for c in capa_result.checks), "CAPA cross-owner evidence must fail"
    assert any(c.subject_id == evidence.evidence_id and c.status == "FAILED"
               for c in timeline_result.checks), "Timeline cross-owner evidence must fail"
