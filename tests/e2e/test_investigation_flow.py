"""E2E — master §14 (full investigation flow, Phase 7).

Scenario (master §14):
1. Upload synthetic SOP + deviation report documents.
2. Create a deviation investigation (associate documents, batch, equipment).
3. Run stages: analysis → historical → timeline → RCA → CAPA → SOP consistency → report.
4. Verify artifacts (timeline, hypotheses, CAPA proposals, report).
5. Submit for human review → approve (human).
6. Verify AI cannot approve (SYSTEM role) (master §5/§6).

Route paths are resolved from the route tables (no hardcoded spellings).
"""

from __future__ import annotations

import io

import fitz
import pytest

from fastapi.testclient import TestClient

from pharmaguard import api as pharmaguard_api
from pharmaguard.main import app
from pharmaguard.storage.sqlite import (
    ORMAuditEvent,
    get_evidence,
    get_investigation,
    list_root_cause_hypotheses,
    session_scope,
)
from sqlalchemy import text

PRODUCTION_DB = "D:/pharmaguard-ai/data/pharmaguard.db"

INV_ROUTER = pharmaguard_api.investiguations_router


def _routes(router, method="POST", fragment=""):
    return [
        r.path
        for r in router.routes
        if fragment in getattr(r, "path", "") and method in getattr(r, "methods", set())
    ]


def _post(client, router, fragment, **params):
    path = _routes(router, "POST", fragment)[0]
    for k, v in params.items():
        path = path.replace("{" + k + "}", str(v))
    return client.post(path, **params)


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


def test_full_investigation_flow(client: TestClient):
    # 1. Upload synthetic documents (master §A).
    upload_path = _routes(pharmaguard_api.documents_router, "POST")[0]
    resp = client.post(upload_path, files={"file": ("SOP-001.pdf", _make_pdf(
        "SOP-001 — Standard Operating Procedure: verify valve open before filling. Campaign C42."
    ), "application/pdf")})
    assert resp.status_code == 200, resp.text
    sop = resp.json()
    assert sop["doc_type"] == "sop"
    assert sop["status"] == "draft"  # master §8

    resp = client.post(upload_path, files={"file": ("deviation_report_D-001.pdf", _make_pdf(
        "Sensor T-101 reported 26.1C at 2026-11-21 10:05:00 during Campaign C42 at EQ-01; Batch B-42. "
        "Deviation D-001 reported on 2026-11-21 10:00:00 (synthetic measurement)."
    ), "application/pdf")})
    assert resp.status_code == 200, resp.text
    devrep = resp.json()

    # 2. Create investigation (master §6).
    create_path = _routes(INV_ROUTER, "POST")[0]
    resp = client.post(create_path, json={
        "title": "Deviation during Campaign C42 — E2E (synthetic, fictional data)",
        "description": "Synthetic investigation scenario — E2E test (master §14).",
        "priority": 3,
        "document_ids": [sop["document_id"], devrep["document_id"]],
        "equipment_ids": ["EQ-01"],
        "batch_ids": ["B-42"],
    })
    assert resp.status_code == 200, resp.text
    inv = resp.json()
    assert inv["status"] == "created"
    inv_id = inv["investigation_id"]

    # Associate documents (master §5: CREATED → DOCUMENT_COLLECTION).
    assoc_path = _routes(INV_ROUTER, "POST", "documents")[0].replace("{investigation_id}", inv_id)
    resp = client.post(assoc_path, json={"document_ids": [sop["document_id"], devrep["document_id"]]})
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "document_collection"

    # 3. Run stages (master §5).
    def run_stage(fragment: str):
        path = _routes(INV_ROUTER, "POST", fragment)[0].replace("{investigation_id}", inv_id)
        r = client.post(path)
        assert r.status_code == 200, f"{fragment}: {r.text}"
        return r.json()

    run_stage("run-analysis")
    run_stage("run-retrieval")
    run_stage("run-historical")
    run_stage("run-timeline")
    run_stage("run-rca")
    run_stage("run-verify")
    run_stage("run-capa")
    run_stage("run-sop-consistency")
    resp = run_stage("run-report")
    assert resp["status"] == "report_generation"

    # 4. Artifacts (master §10).
    artifacts_path = _routes(INV_ROUTER, "GET", "artifacts")[0].replace("{investigation_id}", inv_id)
    resp = client.get(artifacts_path)
    assert resp.status_code == 200
    arts = resp.json()
    assert arts["investigation"]["status"] == "report_generation"
    assert arts["timeline_events"] != []
    assert any("Campaign C42" in e["description"] for e in arts["timeline_events"])
    assert len(arts["hypotheses"]) >= 1
    assert all(h["status"] == "candidate" for h in arts["hypotheses"])  # master §2.2
    assert len(arts["capa_recommendations"]) >= 1
    assert all(c["approval_status"] == "proposed" for c in arts["capa_recommendations"])  # master §F
    assert any(r["status"] == "draft" for r in arts["reports"])

    # 5. Submit for review (master §5).
    submit_path = _routes(INV_ROUTER, "POST", "submit-review")[0].replace("{investigation_id}", inv_id)
    resp = client.post(submit_path)
    assert resp.status_code == 200 and resp.json()["status"] == "human_review"

    # 4b. Persisted artifacts — evidence materialization/resolution, timeline
    # provenance, RCA supporting evidence.
    with session_scope() as s:
        assert any(e.get("value") == 26.1 for e in arts["timeline_events"] if e.get("value") is not None)
        import json
        from pharmaguard.storage.sqlite import ORMEvidence, ORMTimelineEvent
        evidence_rows = s.query(ORMEvidence).filter_by(investigation_id=inv_id).all()
        assert evidence_rows, "evidence materialized"
        for row in evidence_rows:
            assert row.source_hash and row.exact_quote and row.document_id and row.document_version
            assert get_evidence(s, row.evidence_id) is not None, "read-after-write"
        for h in list_root_cause_hypotheses(s, inv_id):
            for eid in h.supporting_evidence_ids:
                assert get_evidence(s, eid) is not None, f"RCA supporting evidence {eid} must resolve"
        tl_rows = s.query(ORMTimelineEvent).filter_by(investigation_id=inv_id).all()
        for t in tl_rows:
            for eid in json.loads(t.evidence_ids or "[]"):
                assert get_evidence(s, eid) is not None

    # 5. Production database isolation guard (master §8).
    with session_scope() as s:
        paths = [r[2] for r in s.execute(text("PRAGMA database_list")).fetchall() if r[2]]
        assert all(p.replace("\\", "/") != PRODUCTION_DB for p in paths)

    # 6. AI cannot approve (no mutation); human can + audit record (master §5/§6).
    approve_path = _routes(INV_ROUTER, "POST", "approve")[0].replace("{investigation_id}", inv_id)
    with session_scope() as s:
        inv_before = get_investigation(s, inv_id)
    r = client.post(approve_path, headers={"X-Actor-Role": "system", "X-Actor-Id": "agent-e2e"})
    assert r.status_code == 403, r.text
    with session_scope() as s:
        inv_after = get_investigation(s, inv_id)
        assert inv_after.status == "human_review"
        assert inv_after.reviewed_by is None and inv_after.review_action is None
    r = client.post(approve_path, headers={"X-Actor-Role": "qa_approver", "X-Actor-Id": "qa-approver@x.com"})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    assert r.json()["reviewed_by"] == "qa-approver@x.com"
    with session_scope() as s:
        audit = s.query(ORMAuditEvent).filter(
            ORMAuditEvent.entity_id == inv_id, ORMAuditEvent.action.like("%->approved")).all()
        assert any(a.actor_id == "qa-approver@x.com" and a.timestamp for a in audit)

    close_path = _routes(INV_ROUTER, "POST", "close")[0].replace("{investigation_id}", inv_id)
    r = client.post(close_path, headers={"X-Actor-Role": "qa_approver", "X-Actor-Id": "qa-approver@x.com"})
    assert r.status_code == 200 and r.json()["status"] == "closed"
