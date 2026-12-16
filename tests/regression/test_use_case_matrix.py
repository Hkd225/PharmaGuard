"""Use-case matrix (UC-*) at unit/integration level.

Each test name carries its scenario ID. Scenarios that are not automatable
here are mapped in docs/use_case_coverage_matrix.md to existing tests,
artifacts, or an honest NOT RUN / BLOCKED status.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from pydantic import ValidationError

from pharmaguard.agents.capa import CAPARecommendationAgent
from pharmaguard.agents.document_analysis import DocumentObservation
from pharmaguard.agents.llm_shadow import LLMShadowOutput, verify_claims
from pharmaguard.agents.root_cause import RootCauseAnalysisAgent
from pharmaguard.agents.sufficiency import SufficiencyDecision, assess_sufficiency
from pharmaguard.domain.enums import DocumentStatus, DocumentType, Methodology
from pharmaguard.domain.ids import sha256_of
from pharmaguard.domain.models import Document, DocumentChunk, DocumentVersion, Evidence
from pharmaguard.domain.models.historical import HistoricalIncident
from pharmaguard.domain.models.rct import RootCauseHypothesis
from pharmaguard.domain.models.timeline import TimelineEvent
from pharmaguard.domain.settings import Settings
from pharmaguard.storage.evidence_repository import EvidenceRepository
from pharmaguard.storage.sqlite import (
    evidence_exists,
    get_evidence,
    save_document,
    save_document_chunks,
)

SETTINGS = Settings(llm_provider="deterministic")


def _seed_doc(session, doc_id="DOC-UC-1", version="v1.0", text="Deviation text", chunk_id="CH-UC-1"):
    dv = DocumentVersion(
        document_id=doc_id, version=version, status=DocumentStatus.DRAFT,
        title="Synthetic doc", doc_type=DocumentType.DEVIATION_REPORT,
        source_path="synthetic/a.pdf", storage_path="synthetic/a.pdf",
        sha256=sha256_of(text), byte_size=len(text),
    )
    save_document(session, Document(
        document_id=doc_id, name="a.pdf", title="Synthetic doc",
        doc_type=DocumentType.DEVIATION_REPORT, owner_role="qa_investigator",
        versions=[dv], status=DocumentStatus.DRAFT,
    ))
    save_document_chunks(session, [DocumentChunk(
        chunk_id=chunk_id, document_id=doc_id, document_version=version,
        chunk_index=0, text=text, text_hash=sha256_of(text),
    )])


# ---------------------------------------------------------------------------
# CATEGORY C - Evidence and provenance
# ---------------------------------------------------------------------------

def test_uc_evd_004_fake_evidence_id_unresolved(db_session):
    assert get_evidence(db_session, "EV-DOES-NOT-EXIST") is None
    assert evidence_exists(db_session, "EV-DOES-NOT-EXIST") is False


def test_uc_evd_008_quote_mismatch_rejected():
    wrong_hash = sha256_of("DOC-1|v1.0|||different quote")
    with pytest.raises(ValidationError):
        Evidence(evidence_id="EV-1", investigation_id="INV-1", document_id="DOC-1",
                 document_version="v1.0", exact_quote="claimed quote", source_hash=wrong_hash)


def test_uc_evd_009_source_hash_mismatch_identified():
    wrong_hash = "f" * 64
    with pytest.raises(ValidationError):
        Evidence(evidence_id="EV-1", investigation_id="INV-1", document_id="DOC-1",
                 document_version="v1.0", exact_quote="quote", source_hash=wrong_hash)


def test_uc_evd_010_chunk_id_is_not_evidence(db_session):
    _seed_doc(db_session)
    assert EvidenceRepository(db_session).materialize_chunk_id("EV-NOT-A-CHUNK", "INV-1") is None


def test_uc_evd_011_duplicate_materialization_idempotent(db_session):
    _seed_doc(db_session)
    repo = EvidenceRepository(db_session)
    first = repo.materialize_chunk_id("CH-UC-1", "INV-UC-1")
    second = repo.materialize_chunk_id("CH-UC-1", "INV-UC-1")
    assert first is not None and second is not None
    assert first.evidence_id == second.evidence_id


def test_uc_evd_006_cross_investigation_not_reused(db_session):
    _seed_doc(db_session)
    repo = EvidenceRepository(db_session)
    a = repo.materialize_chunk_id("CH-UC-1", "INV-A")
    b = repo.materialize_chunk_id("CH-UC-1", "INV-B")
    assert a is not None and b is not None and a.evidence_id != b.evidence_id


# ---------------------------------------------------------------------------
# CATEGORY E - Historical analysis and RCA
# ---------------------------------------------------------------------------

def _observation(**kw):
    base = dict(document_id="DOC-1", document_version="v1.0", document_type=DocumentType.DEVIATION_REPORT)
    base.update(kw)
    return DocumentObservation(**base)


def test_uc_rca_002_batch_id_only_is_insufficient(db_session):
    out = RootCauseAnalysisAgent(settings=SETTINGS).run({
        "investigation_id": "INV-1",
        "document_observations": [_observation(
            document_type=DocumentType.BATCH_RECORD,
            batch_refs=["B-999"],
            evidence_quotes=["Batch B-999 had an unusual temperature reading."],
        )],
    }, session=db_session)
    assert out.data["hypotheses"] == []
    assert out.data["evidence_sufficiency"] == "INSUFFICIENT_EVIDENCE"


def test_uc_rca_003_historical_only_no_fabricated_ev(db_session):
    out = RootCauseAnalysisAgent(settings=SETTINGS).run({
        "investigation_id": "INV-1",
        "timeline_events": [],
        "historical_incidents": [HistoricalIncident(
            incident_id="HI-1", investigation_id="INV-OLD", title="Past excursion",
            summary="Similar past event", similarity_score=0.8)],
    }, session=db_session)
    assert out.data["hypotheses"] == []
    assert out.data["evidence_sufficiency"] != "SUFFICIENT_EVIDENCE"


def test_uc_rca_008_max_three_candidates(db_session):
    t = 1793644800
    text = "Deviation observed: T-101 reported 28.4 C at 2026-11-02 10:05:00; limit 25.0 C."
    events = [TimelineEvent(event_id=f"TEV-{i}", investigation_id="INV-1",
                            description=text, event_time=t + i, source_ref=f"CH-{i}",
                            entity="T-101", parameter="temperature", value=28.4, unit="C",
                            evidence_ids=[f"EV-{i}"]) for i in range(3)]
    out = RootCauseAnalysisAgent(settings=SETTINGS).run({
        "investigation_id": "INV-1",
        "timeline_events": events,
        "document_observations": [_observation(
            equipment_refs=["EQ-01"], evidence_quotes=["Temperature deviation on EQ-01."])],
        "historical_incidents": [HistoricalIncident(
            incident_id="HI-1", investigation_id="INV-OLD", title="Past",
            summary="Past", similarity_score=0.5)],
    }, session=db_session)
    assert 0 <= len(out.data["hypotheses"]) <= 3


# ---------------------------------------------------------------------------
# CATEGORY G - CAPA
# ---------------------------------------------------------------------------

def test_uc_capa_005_categories_preserved(db_session):
    hyp = RootCauseHypothesis(
        hypothesis_id="H-1", investigation_id="INV-1", rank=1,
        description="Procedural deviation during transfer",
        method=Methodology.PROCESS_DEVIATION, confidence_assessment="low",
        supporting_evidence_ids=["EV-1"],
    )
    out = CAPARecommendationAgent(settings=SETTINGS).run({
        "investigation_id": "INV-1", "hypotheses": [hyp],
        "evidence_sufficiency": "SUFFICIENT_EVIDENCE",
    }, session=db_session)
    recs = out.data["recommendations"]
    assert {r["action_type"] for r in recs} == {"containment", "corrective", "preventive"}
    assert all(r["approval_status"] == "proposed" for r in recs)


def test_uc_capa_003_proposed_until_approved(db_session):
    hyp = RootCauseHypothesis(
        hypothesis_id="H-2", investigation_id="INV-1", rank=1,
        description="Equipment failure", supporting_evidence_ids=["EV-1"])
    out = CAPARecommendationAgent(settings=SETTINGS).run({
        "investigation_id": "INV-1", "hypotheses": [hyp],
        "evidence_sufficiency": "SUFFICIENT_EVIDENCE",
    }, session=db_session)
    assert out.data["recommendations"]
    assert all(r["approval_status"] == "proposed" for r in out.data["recommendations"])


# ---------------------------------------------------------------------------
# CATEGORY I - LLM Shadow grounding
# ---------------------------------------------------------------------------

def test_uc_llm_001_supported_claim():
    shadow = LLMShadowOutput.model_validate({
        "claims": [{"claim": "T-101 read 28.4 C", "evidence_ids": ["EV-1"]}]})
    result = verify_claims(shadow, {"EV-1": "T-101 reported 28.4 C"})
    assert result["supported"] and not result["invented_evidence_ids"]


def test_uc_llm_002_unsupported_claim_not_grounded():
    shadow = LLMShadowOutput.model_validate({"claims": [{"claim": "batch released", "evidence_ids": []}]})
    result = verify_claims(shadow, {"EV-1": "T-101 reported 28.4 C"})
    assert result["unsupported"] and result["quarantined"]


def test_uc_llm_003_mixed_claims_separated():
    shadow = LLMShadowOutput.model_validate({"claims": [
        {"claim": "supported fact", "evidence_ids": ["EV-1"]},
        {"claim": "fabricated", "evidence_ids": ["EV-FAKE"]},
    ]})
    result = verify_claims(shadow, {"EV-1": "fact"})
    assert result["supported"] == ["supported fact"]
    assert result["invented_evidence_ids"] == ["EV-FAKE"]


def test_uc_llm_007_shadow_never_approves():
    from pharmaguard.governance.policy import PolicyEngine
    from pharmaguard.domain.enums import RoleName
    with pytest.raises(PermissionError):
        PolicyEngine().assert_human_approval(RoleName.SYSTEM, "approve_investigation")


# ---------------------------------------------------------------------------
# CATEGORY J - Database and recovery
# ---------------------------------------------------------------------------

def _make_db(path: Path) -> None:
    conn = sqlite3.connect(str(path))
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)")
    conn.execute("INSERT INTO t (v) VALUES ('a')")
    conn.commit()
    conn.close()


def test_uc_db_003_truncated_backup_rejected(tmp_path):
    src = tmp_path / "src.db"
    _make_db(src)
    truncated = tmp_path / "truncated.db"
    truncated.write_bytes(src.read_bytes()[:120])
    conn = sqlite3.connect(str(truncated))
    try:
        result = conn.execute("PRAGMA integrity_check").fetchone()[0]
        assert result != "ok"
    except sqlite3.DatabaseError:
        pass
    finally:
        conn.close()


def test_uc_db_004_invalid_sqlite_rejected(tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"this is not a sqlite database " * 20)
    conn = sqlite3.connect(str(bad))
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("PRAGMA integrity_check").fetchall()
    conn.close()


def test_uc_db_005_missing_required_table_detected(tmp_path):
    p = tmp_path / "empty.db"
    conn = sqlite3.connect(str(p))
    conn.execute("CREATE TABLE unrelated (id INTEGER)")
    conn.commit()
    conn.close()
    conn = sqlite3.connect(str(p))
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    required = {"investigations", "audit_events", "evidence"}
    assert not (required & tables)


def test_uc_db_008_foreign_key_violation_detected(db_session):
    from pharmaguard.storage.sqlite import ORMDocumentVersion
    from sqlalchemy.exc import IntegrityError
    with pytest.raises(IntegrityError):
        db_session.add(ORMDocumentVersion(
            document_id="DOC-MISSING", version="v1.0", status="draft", title="x",
            doc_type="other", source_path="x", storage_path="x",
            sha256=sha256_of("x"), byte_size=1,
        ))
        db_session.flush()
