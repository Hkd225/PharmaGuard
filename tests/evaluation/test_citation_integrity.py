"""F2 — Canonical evidence identity (master §F2 — remediation).

E2E-lite (master §14): run the full investigation workflow through the
existing API and assert the F2 invariants:

- Every persisted supporting_evidence_id resolves to an existing Evidence.
- Timeline events reference canonical EV-* IDs (never CH-* chunk IDs).
- Historical incident IDs live in a separate field (H3).
- EvidenceVerificationEngine reports zero dangling citations.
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
    list_root_cause_hypotheses,
    list_timeline_events,
    session_scope,
)
from pharmaguard.verification import EvidenceVerificationEngine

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
    return client.post(path)


def _make_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


SOP_TEXT = (
    "Environmental Temperature Monitoring Procedure (F2 validation — fictional)\n\n"
    "Version 1.0\n"
    "1. Normal operating temperature: 18C to 25C.\n"
    "2. Excursions above 25C lasting 15 minutes or longer require investigation."
)
DEV_TEXT = (
    "Synthetic Deviation Report D-F2 — SYNTHETIC TEST DOCUMENT (fictional)\n\n"
    "Incident: Batch B-24017 at AHU-02, sensor T-101.\n"
    "Observations:\n"
    "- 2026-10-15 08:12 — T-101 reported 26.1C.\n"
    "- 2026-10-15 08:18 — T-101 reported 27.0C.\n"
    "The cause is not established."
)


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def _run_investigation(client) -> str:
    upload_path = _routes(pharmaguard_api.documents_router, "POST")[0]
    sop = client.post(
        upload_path,
        files={"file": ("SOP-ENV-001.pdf", _make_pdf(SOP_TEXT), "application/pdf")},
    ).json()
    dev = client.post(
        upload_path,
        files={"file": ("DEV-F2.pdf", _make_pdf(DEV_TEXT), "application/pdf")},
    ).json()
    resp = client.post(_routes(INV_ROUTER, "POST")[0], json={
            "title": "F2 validation — canonical evidence (synthetic, fictional)",
            "description": "E2E-lite for F2/F1 remediation (master §14).",
            "priority": 3,
            "document_ids": [sop["document_id"], dev["document_id"]],
        })
    assert resp.status_code == 200, resp.text
    inv_id = resp.json()["investigation_id"]
    client.post(
        _routes(INV_ROUTER, "POST", "documents")[0].replace("{investigation_id}", inv_id),
        json={"document_ids": [sop["document_id"], dev["document_id"]]},
    )
    for frag in [
        "run-analysis", "run-retrieval", "run-historical", "run-timeline",
        "run-rca", "run-verify", "run-capa", "run-sop-consistency", "run-report",
    ]:
        r = _post(client, INV_ROUTER, frag, investigation_id=inv_id)
        assert r.status_code == 200, f"{frag}: {r.text[:200]}"
    return inv_id


def test_f2_all_refs_resolve(client):
    inv_id = _run_investigation(client)
    with session_scope() as session:
        inv = get_investigation(session, inv_id)
        evidence = list_evidence(session, inv_id)
        evidence_ids = {e.evidence_id for e in evidence}
        hyps = list_root_cause_hypotheses(session, inv_id)
        timeline = list_timeline_events(session, inv_id)
        capas = [
            c for out in inv.agent_outputs if out.output_type == "capa_proposals"
            for c in out.data.get("recommendations", [])
        ]

        # 1. Retrieved chunk → canonical EV record materialized.
        assert evidence_ids, "run-retrieval must materialize canonical Evidence rows (F2)"
        for e in evidence:
            assert e.evidence_id and e.evidence_id.startswith("EV-")
            assert e.source_hash

        # 2. Timeline events reference EV-* IDs.
        for e in timeline:
            for eid in e.evidence_ids:
                assert eid in evidence_ids, f"dangling timeline evidence {eid}"

        # 3. RCA supporting IDs are EV-* and resolve (F2 invariant).
        for h in hyps:
            for eid in h.supporting_evidence_ids:
                assert eid in evidence_ids, f"dangling RCA evidence {eid}"
            # 4. Historical incident IDs are separate (H3).
            for hid in h.historical_incident_ids:
                assert hid.startswith("HI-")

        # 5. CAPA supporting evidence + SOP references resolve (F2/F3).
        for c in capas:
            for eid in c.get("supporting_evidence_ids", []):
                assert eid in evidence_ids, f"dangling CAPA evidence {eid}"
            for sopr in c.get("sop_references", []):
                assert sopr["evidence_ids"], "SOP refs carry their evidence (F3)"
                assert all(x in evidence_ids for x in sopr["evidence_ids"])

        # 6. Verification engine resolves everything (master §E).
        ver = EvidenceVerificationEngine().verify_investigation(session, inv_id)
        failed = [c.subject_id for c in ver.checks if c.status == "FAILED"]
        assert not failed, f"dangling citations: {failed}"

        # 7. D4 — timeline carries measured values from the DEV chunk (master §D4).
        with_meas = [e for e in timeline if e.value is not None]
        assert any(e.value == 26.1 for e in with_meas), "timeline must carry 26.1C (D4)"
        assert any(e.value == 27.0 for e in with_meas), "timeline must carry 27.0C (D4)"
