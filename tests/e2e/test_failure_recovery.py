"""F — failure recovery at intermediate stages using test-only fault injection.

Each test: run pipeline up to the failure, inject a controlled failure into
the stage's production agent, assert the failure is explicit (HTTP 500) and
the investigation state is unchanged, then retry without the injection and
assert the retry succeeds. Production DB is never written.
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


@pytest.fixture()
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def _create_and_run(client, suffix: str, stop_before: str | None = None):
    """Create investigation and run stages until (excluding) stop_before."""
    upload = _routes(pharmaguard_api.documents_router, "POST")[0]
    r1 = client.post(upload, files={"file": (
        f"SOP-{suffix}.pdf", _make_pdf(f"SOP-{suffix}: verify valve. Campaign C42."), "application/pdf")})
    r2 = client.post(upload, files={"file": (
        f"DEV-{suffix}.pdf",
        _make_pdf(f"Sensor T-101 reported 26.1C at 2026-11-21 10:05:00 during Campaign C42 at EQ-01; Batch B-42. "
                  f"Deviation D-{suffix} reported on 2026-11-21 10:00:00 (synthetic measurement)."),
        "application/pdf")})
    r = client.post(_routes(INV_ROUTER, "POST")[0], json={
        "title": f"Recovery {suffix} — synthetic", "description": "E2E recovery scenario.",
        "priority": 3, "document_ids": [r1.json()["document_id"], r2.json()["document_id"]]})
    inv_id = r.json()["investigation_id"]
    client.post(_routes(INV_ROUTER, "POST", "documents")[0].replace("{investigation_id}", inv_id),
                json={"document_ids": [r1.json()["document_id"], r2.json()["document_id"]]})
    stages = ["run-analysis", "run-retrieval", "run-historical", "run-timeline",
              "run-rca", "run-verify", "run-capa", "run-sop-consistency", "run-report"]
    for frag in stages:
        if stop_before and frag == stop_before:
            break
        rr = client.post(_routes(INV_ROUTER, "POST", frag)[0].replace("{investigation_id}", inv_id))
        assert rr.status_code == 200, f"{frag}: {rr.text}"
    return inv_id


def _status(inv_id):
    with session_scope() as s:
        return get_investigation(s, inv_id).status


def _run_stage(client, inv_id, frag):
    return client.post(_routes(INV_ROUTER, "POST", frag)[0].replace("{investigation_id}", inv_id))


class _Boom:
    def __init__(self, message):
        self.message = message

    def __call__(self, *args, **kwargs):
        raise RuntimeError(self.message)


def _assert_failure_and_retry(client, monkeypatch, inv_id, frag, stage, target_cls, attr, expect_after=None):
    assert _status(inv_id) == stage
    monkeypatch.setattr(target_cls, attr, _Boom("injected failure"))
    r = _run_stage(client, inv_id, frag)
    assert r.status_code == 500
    assert _status(inv_id) == stage
    monkeypatch.undo()
    r = _run_stage(client, inv_id, frag)
    assert r.status_code == 200
    if expect_after:
        assert _status(inv_id) == expect_after


# ---------------------------------------------------------------------------
# F1 — retrieval failure
# ---------------------------------------------------------------------------

def test_f1_retrieval_failure(client, monkeypatch):
    inv_id = _create_and_run(client, "F1", stop_before="run-retrieval")
    assert _status(inv_id) == "document_processing"
    from pharmaguard.retrieval import HybridRetriever
    _assert_failure_and_retry(client, monkeypatch, inv_id, "run-retrieval", "document_processing",
                              HybridRetriever, "retrieve", expect_after="retrieval")


# ---------------------------------------------------------------------------
# F2 — timeline reconstruction failure
# ---------------------------------------------------------------------------

def test_f2_timeline_failure(client, monkeypatch):
    inv_id = _create_and_run(client, "F2", stop_before="run-timeline")
    assert _status(inv_id) == "historical_analysis"
    from pharmaguard.agents.timeline import TimelineReconstructionAgent
    _assert_failure_and_retry(client, monkeypatch, inv_id, "run-timeline", "historical_analysis",
                              TimelineReconstructionAgent, "run",
                              expect_after="timeline_reconstruction")


# ---------------------------------------------------------------------------
# F3 — evidence verification failure
# ---------------------------------------------------------------------------

def test_f3_verification_failure(client, monkeypatch):
    inv_id = _create_and_run(client, "F3", stop_before="run-verify")
    assert _status(inv_id) == "root_cause_analysis"
    from pharmaguard.verification.engine import EvidenceVerificationEngine
    _assert_failure_and_retry(client, monkeypatch, inv_id, "run-verify", "root_cause_analysis",
                              EvidenceVerificationEngine, "verify_investigation",
                              expect_after="evidence_verification")


# ---------------------------------------------------------------------------
# F4 — RCA failure
# ---------------------------------------------------------------------------

def test_f4_rca_failure(client, monkeypatch):
    inv_id = _create_and_run(client, "F4", stop_before="run-rca")
    assert _status(inv_id) == "timeline_reconstruction"
    from pharmaguard.agents.root_cause import RootCauseAnalysisAgent
    _assert_failure_and_retry(client, monkeypatch, inv_id, "run-rca", "timeline_reconstruction",
                              RootCauseAnalysisAgent, "run", expect_after="root_cause_analysis")


# ---------------------------------------------------------------------------
# F5 — CAPA generation failure
# ---------------------------------------------------------------------------

def test_f5_capa_failure(client, monkeypatch):
    inv_id = _create_and_run(client, "F5", stop_before="run-capa")
    assert _status(inv_id) == "evidence_verification"
    from pharmaguard.agents.capa import CAPARecommendationAgent
    _assert_failure_and_retry(client, monkeypatch, inv_id, "run-capa", "evidence_verification",
                              CAPARecommendationAgent, "run", expect_after="capa_recommendation")


# ---------------------------------------------------------------------------
# F6 — report generation failure
# ---------------------------------------------------------------------------

def test_f6_report_failure(client, monkeypatch):
    inv_id = _create_and_run(client, "F6", stop_before="run-report")
    assert _status(inv_id) == "sop_consistency_check"
    from pharmaguard.agents.report import ReportGenerationAgent
    _assert_failure_and_retry(client, monkeypatch, inv_id, "run-report", "sop_consistency_check",
                              ReportGenerationAgent, "run", expect_after="report_generation")
