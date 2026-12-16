"""E2E integrity — B: provenance, C: governance audit, D: CAPA/report traceability.

Runs the real end-to-end pipeline against the isolated temporary test DB and
asserts provenance, governance invariants and CAPA/report traceability.
"""

from __future__ import annotations

import io

import fitz
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from pharmaguard import api as pharmaguard_api
from pharmaguard.domain.enums import ActorType, RoleName
from pharmaguard.main import app
from pharmaguard.storage.sqlite import (
    ORMAuditEvent,
    ORMCAPARecommendation,
    ORMEvidence,
    get_capa_recommendation,
    get_evidence,
    get_investigation,
    get_root_cause_hypothesis,
    list_investigation_reports,
    list_root_cause_hypotheses,
    list_timeline_events,
    session_scope,
)

PRODUCTION_DB = "D:/pharmaguard-ai/data/pharmaguard.db"

INV_ROUTER = pharmaguard_api.investiguations_router


def _routes(router, method="POST", fragment=""):
    return [
        r.path
        for r in router.routes
        if fragment in getattr(r, "path", "") and method in getattr(r, "methods", set())
    ]


def _make_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def _create_investigation(client, suffix: str) -> str:
    upload = _routes(pharmaguard_api.documents_router, "POST")[0]
    resp = client.post(upload, files={"file": (
        f"SOP-{suffix}.pdf",
        _make_pdf(f"SOP-{suffix}: verify valve open before filling. Campaign C42."),
        "application/pdf",
    )})
    assert resp.status_code == 200
    sop = resp.json()
    resp = client.post(upload, files={"file": (
        f"deviation_report_{suffix}.pdf",
        _make_pdf(
            f"Sensor T-101 reported 26.1C at 2026-11-21 10:05:00 during Campaign C42 at EQ-01; "
            f"Batch B-42. Deviation D-{suffix} reported on 2026-11-21 10:00:00 (synthetic measurement)."
        ),
        "application/pdf",
    )})
    assert resp.status_code == 200
    dev = resp.json()
    resp = client.post(_routes(INV_ROUTER, "POST")[0], json={
        "title": f"Integrity investigation {suffix} — synthetic (fictional data)",
        "description": "E2E integrity scenario — master §14.",
        "priority": 3,
        "document_ids": [sop["document_id"], dev["document_id"]],
        "equipment_ids": ["EQ-01"], "batch_ids": ["B-42"],
    })
    assert resp.status_code == 200
    inv_id = resp.json()["investigation_id"]
    resp = client.post(
        _routes(INV_ROUTER, "POST", "documents")[0].replace("{investigation_id}", inv_id),
        json={"document_ids": [sop["document_id"], dev["document_id"]]},
    )
    assert resp.status_code == 200
    return inv_id


def _run_pipeline(client, inv_id: str) -> None:
    for frag in ["run-analysis", "run-retrieval", "run-historical", "run-timeline",
                 "run-rca", "run-verify", "run-capa", "run-sop-consistency", "run-report"]:
        r = client.post(_routes(INV_ROUTER, "POST", frag)[0].replace("{investigation_id}", inv_id))
        assert r.status_code == 200, f"{frag}: {r.text}"


# ---------------------------------------------------------------------------
# B — evidence provenance verification (read-after-write, ownership, hash)
# ---------------------------------------------------------------------------

def test_b1_evidence_provenance_and_rca_consistency(client):
    inv_id = _create_investigation(client, "B1")
    _run_pipeline(client, inv_id)

    with session_scope() as session:
        inv = get_investigation(session, inv_id)
        rows = session.query(ORMEvidence).filter_by(investigation_id=inv_id).all()
        assert rows, "evidence materialized for the investigation"
        evidence_ids = set()
        for row in rows:
            assert row.investigation_id == inv_id
            assert row.document_id
            assert row.document_version
            assert row.exact_quote
            assert row.source_hash, f"{row.evidence_id}: missing source_hash"
            # Repository read-after-write: resolve immediately after commit.
            assert get_evidence(session, row.evidence_id) is not None
            evidence_ids.add(row.evidence_id)
        # RCA supporting IDs: all are EV-*, resolve, owned by this investigation.
        hyps = list_root_cause_hypotheses(session, inv_id)
        assert hyps
        for hyp in hyps:
            seen = set()
            for eid in hyp.supporting_evidence_ids:
                assert eid.startswith("EV-")
                assert eid not in seen
                seen.add(eid)
                assert eid in evidence_ids, f"dangling RCA evidence {eid}"
        # Timeline references only resolvable EV-* IDs of this investigation.
        for e in list_timeline_events(session, inv_id):
            assert all(eid in evidence_ids for eid in e.evidence_ids)
            assert all(eid.startswith("EV-") for eid in e.evidence_ids)
        assert inv.status == "report_generation"


# ---------------------------------------------------------------------------
# C — governance negative-path and audit testing
# ---------------------------------------------------------------------------

def test_c1_ai_approval_403_no_mutation_and_audit_trail(client):
    inv_id = _create_investigation(client, "C1")
    _run_pipeline(client, inv_id)
    approve = _routes(INV_ROUTER, "POST", "approve")[0].replace("{investigation_id}", inv_id)

    def snapshot():
        with session_scope() as session:
            inv = get_investigation(session, inv_id)
            return inv.status, inv.reviewed_by, inv.review_action

    # 1. AI/system principal → 403, no mutation.
    r = client.post(approve, headers={"X-Actor-Role": "system", "X-Actor-Id": "agent-ci"})
    assert r.status_code == 403
    # 2. QA_INVESTIGATOR (no approval right) → 403, no mutation.
    r = client.post(approve, headers={"X-Actor-Role": RoleName.QA_INVESTIGATOR.value,
                                      "X-Actor-Id": "qa-investigator@x.com"})
    assert r.status_code == 403
    before = snapshot()
    assert before == ("report_generation", None, None)

    # 3. Authorized human approval → 200, real actor identity persisted.
    submit = _routes(INV_ROUTER, "POST", "submit-review")[0].replace("{investigation_id}", inv_id)
    r = client.post(submit)
    assert r.status_code == 200 and r.json()["status"] == "human_review"
    r = client.post(approve, headers={"X-Actor-Role": RoleName.QA_APPROVER.value,
                                      "X-Actor-Id": "qa-approver@x.com"})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    assert r.json()["reviewed_by"] == "qa-approver@x.com"

    # 4. Duplicate approval → 409 (no transition out of approved for approve).
    r = client.post(approve, headers={"X-Actor-Role": RoleName.QA_APPROVER.value,
                                      "X-Actor-Id": "qa-approver@x.com"})
    assert r.status_code == 409
    with session_scope() as session:
        inv = get_investigation(session, inv_id)
        assert inv.status == "approved" and inv.reviewed_by == "qa-approver@x.com"

    # 5. Audit trail persisted: transition to approved with real actor + timestamp.
    with session_scope() as session:
        events = session.query(ORMAuditEvent).filter(
            ORMAuditEvent.entity_id == inv_id,
            ORMAuditEvent.action.like("%->approved"),
            ORMAuditEvent.actor_id == "qa-approver@x.com",
        ).all()
        assert len(events) == 1
        assert events[0].timestamp is not None
        assert events[0].actor_type == ActorType.HUMAN
        assert events[0].new_state == "approved"


def test_c2_human_approval_does_not_auto_approve_capa_or_publish_report(client):
    inv_id = _create_investigation(client, "C2")
    _run_pipeline(client, inv_id)
    submit = _routes(INV_ROUTER, "POST", "submit-review")[0].replace("{investigation_id}", inv_id)
    assert client.post(submit).status_code == 200
    approve = _routes(INV_ROUTER, "POST", "approve")[0].replace("{investigation_id}", inv_id)
    r = client.post(approve, headers={"X-Actor-Role": RoleName.QA_APPROVER.value,
                                      "X-Actor-Id": "qa-approver@x.com"})
    assert r.status_code == 200 and r.json()["status"] == "approved"

    with session_scope() as session:
        inv = get_investigation(session, inv_id)
        caps = session.query(ORMCAPARecommendation).filter_by(investigation_id=inv_id).all()
        assert caps, "CAPA proposals exist for the investigation"
        assert all(c.approval_status == "proposed" and c.approved_by is None for c in caps)
        # Report stays draft — approval does not auto-publish.
        reports = list_investigation_reports(session, inv_id)
        assert all(rp.status == "draft" for rp in reports)
        # Hyps still candidates; their evidence resolves.
        for hyp in list_root_cause_hypotheses(session, inv_id):
            assert hyp.status == "candidate"
            assert all(eid.startswith("EV-") for eid in hyp.supporting_evidence_ids)


# ---------------------------------------------------------------------------
# D — CAPA traceability + report draft status
# ---------------------------------------------------------------------------

def test_d1_capa_traceability_and_report_draft(client):
    inv_id = _create_investigation(client, "D1")
    _run_pipeline(client, inv_id)

    with session_scope() as session:
        inv = get_investigation(session, inv_id)
        hyps = list_root_cause_hypotheses(session, inv_id)
        assert hyps
        hyp_ids = {h.hypothesis_id for h in hyps}
        # Every CAPA links to a hypothesis, is proposed, and is traceable.
        assert inv.capa_ids, "CAPA proposals persisted"
        for cid in inv.capa_ids:
            capa = get_capa_recommendation(session, cid)
            assert capa is not None
            assert capa.hypothesis_id in hyp_ids
            assert capa.approval_status == "proposed" and capa.approved_by is None
            assert capa.description
            assert capa.supporting_evidence_ids, "traceable source evidence"
            assert all(e.startswith("EV-") for e in capa.supporting_evidence_ids)
            assert all(get_evidence(session, e) is not None for e in capa.supporting_evidence_ids)
        # Report is draft — proposed actions are not presented as approved.
        reports = list_investigation_reports(session, inv_id)
        assert reports and all(r.status == "draft" for r in reports)


# ---------------------------------------------------------------------------
# X — production DB isolation guard
# ---------------------------------------------------------------------------

def test_x1_production_db_isolation(client):
    inv_id = _create_investigation(client, "X1")
    _run_pipeline(client, inv_id)
    with session_scope() as session:
        rows = session.execute(text("PRAGMA database_list")).fetchall()
    paths = [r[2] for r in rows if r[2]]
    assert paths
    assert PRODUCTION_DB not in [p.replace("\\", "/") for p in paths]
    assert get_investigation(session, inv_id) is not None
