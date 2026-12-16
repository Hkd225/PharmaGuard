"""F1 — Investigation-scoped retrieval (master §F1 — remediation).

`run_retrieval_stage` must retrieve only documents associated with the
current investigation — never global corpus leakage from earlier
investigations (master §F1).
"""

from __future__ import annotations

import io

import fitz
import pytest
from fastapi.testclient import TestClient

from pharmaguard import api as pharmaguard_api
from pharmaguard.main import app
from pharmaguard.storage.sqlite import (
    get_investigation,
    list_evidence,
    session_scope,
)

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


def _upload(client, name: str, text: str) -> dict:
    resp = client.post(
        _routes(pharmaguard_api.documents_router, "POST")[0],
        files={"file": (name, _make_pdf(text), "application/pdf")},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def test_retrieval_scoped_to_investigation(client):
    # Doc A — investigation A (F1); Doc B — no investigation (must not leak).
    doc_a = _upload(
        client, "F1-A.pdf",
        "Synthetic F1 doc A — SYNTHETIC TEST DOCUMENT (fictional).\n"
        "Description: deviation during Campaign F1-A at EQ-01.",
    )
    _upload(
        client, "F1-B.pdf",
        "Synthetic F1 doc B — SYNTHETIC TEST DOCUMENT (fictional).\n"
        "Description: deviation during Campaign F1-B at EQ-02.",
    )
    resp = client.post(
        _routes(INV_ROUTER, "POST")[0],
        json={
            "title": "F1 scoping test — SYNTHETIC FICTIONAL",
            "description": "run-retrieval must not retrieve unrelated docs (master §F1).",
            "priority": 3,
            "document_ids": [doc_a["document_id"]],
        },
    )
    inv_id = resp.json()["investigation_id"]
    r = client.post(_routes(INV_ROUTER, "POST", "documents")[0].replace("{investigation_id}", inv_id),
                    json={"document_ids": [doc_a["document_id"]]})
    assert r.status_code == 200

    for frag in ["run-analysis", "run-retrieval", "run-historical", "run-timeline"]:
        r = client.post(_routes(INV_ROUTER, "POST", frag)[0].replace("{investigation_id}", inv_id))
        assert r.status_code == 200, f"{frag}: {r.text[:200]}"

    with session_scope() as session:
        inv = get_investigation(session, inv_id)
        evidence = list_evidence(session, inv_id)

    # Every evidence row must originate from a document of the investigation.
    assert evidence, "run-retrieval must produce evidence for its own documents"
    allowed = set(inv.document_ids)
    for e in evidence:
        assert e.document_id in allowed, f"evidence {e.evidence_id} leaked from non-investigation doc"
