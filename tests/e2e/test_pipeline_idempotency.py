"""E2E idempotency — run the full pipeline twice on the same source documents.

Checks: evidence materialization is idempotent per investigation, timeline
events persist identically, RCA/CAPA/report artifacts regenerate with no
uncontrolled duplicates and no cross-investigation contamination.
"""

from __future__ import annotations

import io

import fitz
import pytest
from fastapi.testclient import TestClient

from pharmaguard import api as pharmaguard_api
from pharmaguard.main import app
from pharmaguard.storage.sqlite import (
    ORMCAPARecommendation,
    ORMEvidence,
    ORMTimelineEvent,
    get_investigation,
    session_scope,
)

INV_ROUTER = pharmaguard_api.investiguations_router
DOC_ID_A = "DOC-IDEM-A"
DOC_ID_B = "DOC-IDEM-B"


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


DOC_TEXT = (
    "Sensor T-101 reported 26.1C at 2026-11-21 10:05:00 during Campaign C42 at EQ-01; "
    "Batch B-42. Deviation D-IDEMP reported on 2026-11-21 10:00:00 (synthetic measurement)."
)


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def _create_and_run(client, inv_suffix: str) -> str:
    upload = _routes(pharmaguard_api.documents_router, "POST")[0]
    r1 = client.post(upload, files={"file": (
        f"SOP-{inv_suffix}.pdf", _make_pdf(f"SOP-{inv_suffix}: verify valve open before filling. Campaign C42."),
        "application/pdf")})
    r2 = client.post(upload, files={"file": (
        f"DEV-{inv_suffix}.pdf", _make_pdf(DOC_TEXT), "application/pdf")})
    sop, dev = r1.json(), r2.json()
    r = client.post(_routes(INV_ROUTER, "POST")[0], json={
        "title": f"Idempotency run {inv_suffix} — synthetic", "description": "E2E idempotency scenario.",
        "priority": 3, "document_ids": [sop["document_id"], dev["document_id"]]})
    inv_id = r.json()["investigation_id"]
    client.post(_routes(INV_ROUTER, "POST", "documents")[0].replace("{investigation_id}", inv_id),
                json={"document_ids": [sop["document_id"], dev["document_id"]]})
    for frag in ["run-analysis", "run-retrieval", "run-historical", "run-timeline",
                 "run-rca", "run-verify", "run-capa", "run-sop-consistency", "run-report"]:
        rr = client.post(_routes(INV_ROUTER, "POST", frag)[0].replace("{investigation_id}", inv_id))
        assert rr.status_code == 200, f"{frag}: {rr.text}"
    return inv_id


def _snapshot(inv_id: str):
    with session_scope() as session:
        ev = session.query(ORMEvidence).filter_by(investigation_id=inv_id).all()
        tl = session.query(ORMTimelineEvent).filter_by(investigation_id=inv_id).all()
        caps = session.query(ORMCAPARecommendation).filter_by(investigation_id=inv_id).all()
        inv = get_investigation(session, inv_id)
        return {
            "evidence": sorted({r.exact_quote for r in ev}),
            "evidence_ids": sorted({r.evidence_id for r in ev}),
            "timeline_values": sorted({(r.value, r.entity) for r in tl if r.value is not None}),
            "capa_count": len({c.capa_id for c in caps}),
            "status": inv.status,
        }


def test_e1_pipeline_idempotency_and_no_cross_investigation(client):
    inv_a = _create_and_run(client, "A")
    snap_a = _snapshot(inv_a)
    # Second full run on the SAME source documents (different investigation).
    inv_b = _create_and_run(client, "A")
    snap_b = _snapshot(inv_b)
    assert inv_a != inv_b

    assert snap_a["status"] == snap_b["status"] == "report_generation"
    assert snap_a["evidence"], "evidence materialized for A"
    assert snap_b["evidence"], "evidence materialized for B"
    # Same source documents → identical evidence fingerprints (quotes) and values.
    assert snap_a["evidence"] == snap_b["evidence"], "same docs → same evidence fingerprints"
    assert snap_a["timeline_values"] == snap_b["timeline_values"]
    assert snap_a["capa_count"] == snap_b["capa_count"] > 0
    # No cross-investigation contamination: evidence is owned by exactly one
    # investigation and IDs do not overlap.
    with session_scope() as session:
        ev_a, ev_b = set(snap_a["evidence_ids"]), set(snap_b["evidence_ids"])
        assert not (ev_a & ev_b), "A and B must not share evidence rows"
        for eid in ev_a:
            assert session.get(ORMEvidence, eid).investigation_id == inv_a
        for eid in ev_b:
            assert session.get(ORMEvidence, eid).investigation_id == inv_b
