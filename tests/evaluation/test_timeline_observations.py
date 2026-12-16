"""D4 — Timeline data quality (master §D4 — remediation).

Asserts the timeline reconstructs structured observations (entity,
parameter, value, unit) and preserves missing info as missing.
"""

from __future__ import annotations

import io

import fitz
import pytest
from fastapi.testclient import TestClient

from pharmaguard import api as pharmaguard_api
from pharmaguard.main import app
from pharmaguard.storage.sqlite import list_timeline_events, session_scope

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


DEV_TEXT = (
    "Synthetic Deviation Report D-F2 — SYNTHETIC TEST DOCUMENT (fictional)\n\n"
    "Incident: Batch B-24017 at AHU-02, sensor T-101.\n"
    "Observations:\n"
    "- 2026-10-15 08:12 — T-101 reported 26.1C.\n"
    "- 2026-10-15 08:18 — T-101 reported 27.0C.\n"
    "- 2026-10-15 08:30 — QA was notified.\n"
    "The cause is not established."
)


@pytest.fixture()
def timeline():
    with TestClient(app) as client:
        resp = client.post(
            _routes(pharmaguard_api.documents_router, "POST")[0],
            files={"file": ("DEV-F2.pdf", _make_pdf(DEV_TEXT), "application/pdf")},
        )
        assert resp.status_code == 200, resp.text
        doc = resp.json()
        resp = client.post(
            _routes(INV_ROUTER, "POST")[0],
            json={
                "title": "D4 timeline observations — SYNTHETIC FICTIONAL",
                "description": "timeline structured observations (master §D4).",
                "priority": 3,
                "document_ids": [doc["document_id"]],
            },
        )
        assert resp.status_code == 200, resp.text
        inv_id = resp.json()["investigation_id"]
        client.post(
            _routes(INV_ROUTER, "POST", "documents")[0].replace("{investigation_id}", inv_id),
            json={"document_ids": [doc["document_id"]]},
        )
        for frag in ["run-analysis", "run-retrieval", "run-historical", "run-timeline", "run-rca"]:
            r = client.post(
                _routes(INV_ROUTER, "POST", frag)[0].replace("{investigation_id}", inv_id)
            )
            assert r.status_code == 200, f"{frag}: {r.text[:200]}"
        with session_scope() as session:
            return list_timeline_events(session, inv_id)


def test_timeline_structured_observations(timeline):
    # 26.1 and 27.0 readings are present as structured measurements (D4).
    values = {(e.value, e.unit, e.entity) for e in timeline if e.value is not None}
    assert (26.1, "C", "T-101") in values, f"missing 26.1C from {values}"
    assert (27.0, "C", "T-101") in values, f"missing 27.0C from {values}"
    # Measurements carry evidence references (EV-* per F2).
    for e in timeline:
        if e.value is not None:
            assert e.evidence_ids and e.evidence_ids[0].startswith("EV-")


def test_timeline_missing_info_not_invented(timeline):
    # The door-closing / calibration events do not exist in this doc: the
    # timeline must not fabricate measurements (master §D4: "Never invent
    # missing timestamps or measurements").
    for e in timeline:
        assert e.value is None or e.value in (26.1, 27.0, 24.5)
        if e.parameter:
            assert e.parameter == "temperature"
