"""F6 — Evidence sufficiency (master §F6 — remediation).

Entity refs (batch IDs) alone must NOT generate ranked root causes.
"""

from __future__ import annotations

import io

import fitz
import pytest
from fastapi.testclient import TestClient

from pharmaguard import api as pharmaguard_api
from pharmaguard.main import app
from pharmaguard.storage.sqlite import get_investigation, session_scope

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


B999_TEXT = (
    "Synthetic Batch Note — SYNTHETIC TEST DOCUMENT (fictional)\n\n"
    "Observations:\n"
    "- Batch B-999 had an unusual temperature reading."
)


@pytest.fixture()
def rca_output():
    with TestClient(app) as client:
        resp = client.post(
            _routes(pharmaguard_api.documents_router, "POST")[0],
            files={"file": ("B999-note.pdf", _make_pdf(B999_TEXT), "application/pdf")},
        )
        assert resp.status_code == 200, resp.text
        doc = resp.json()
        resp = client.post(
            _routes(INV_ROUTER, "POST")[0],
            json={
                "title": "F6 sufficiency — B-999 minimal note (synthetic, fictional)",
                "description": "RCA must return INSUFFICIENT_EVIDENCE (master §F6).",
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
            inv = get_investigation(session, inv_id)
            for out in inv.agent_outputs:
                if out.output_type == "root_cause_hypotheses":
                    return out


def test_minimal_note_is_insufficient(rca_output):
    assert rca_output is not None, "RCA output missing"
    assert rca_output.data.get("insufficient_evidence") is True, (
        "B-999 minimal note must be INSUFFICIENT (master §F6)"
    )
    assert rca_output.data.get("hypotheses") == []
    assert rca_output.data.get("evidence_sufficiency") == "INSUFFICIENT_EVIDENCE"
    assert rca_output.data.get("missing_information"), "missing info must be returned"


def test_sufficiency_status_field_exists():
    from pharmaguard.agents.root_cause import RootCauseHypothesesContract

    c = RootCauseHypothesesContract()
    assert c.evidence_sufficiency in (
        "SUFFICIENT_EVIDENCE", "INSUFFICIENT_EVIDENCE", "NO_DEVIATION_DETECTED"
    )
