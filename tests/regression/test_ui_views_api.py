"""Regression: API-backed dashboard views (conflicts, audit, LLM shadow)."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pharmaguard.main import app

INVESTIGATOR = {"X-Actor-Id": "inv@x", "X-Actor-Role": "qa_investigator"}
AUDITOR = {"X-Actor-Id": "aud@x", "X-Actor-Role": "qa_auditor"}
SYSTEM = {"X-Actor-Id": "agent", "X-Actor-Role": "system"}


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def inv_id(client):
    r = client.post("/investigments", json={
        "title": "UI views regression",
        "description": "Deviation observed: T-101 reported 28.4 C; limit 25.0 C.",
        "priority": 3,
    }, headers=INVESTIGATOR)
    assert r.status_code == 200, r.text
    return r.json()["investigation_id"]


def test_conflicts_view_returns_contextual_findings(client, inv_id):
    r = client.get(f"/investigments/{inv_id}/conflicts", headers=INVESTIGATOR)
    assert r.status_code == 200, r.text
    body = r.json()
    assert "findings" in body and "unresolved_count" in body
    assert isinstance(body["findings"], list)


def test_audit_view_requires_audit_permission(client, inv_id):
    r = client.get(f"/investigments/{inv_id}/audit", headers=INVESTIGATOR)
    assert r.status_code == 403
    r = client.get(f"/investigments/{inv_id}/audit", headers=AUDITOR)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["chain_verified"] is True
    assert body["count"] >= 1
    assert body["events"][0]["event_hash"]
    assert body["events"][0]["previous_hash"]


def test_audit_view_rejects_system_role(client, inv_id):
    # system has no VIEW_AUDIT_LOG
    r = client.get(f"/investigments/{inv_id}/audit", headers=SYSTEM)
    assert r.status_code == 403


def test_llm_shadow_view_is_read_only_and_labelled_experimental(client, inv_id):
    r = client.get(f"/investigments/{inv_id}/llm-shadows", headers=INVESTIGATOR)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["experimental"] is True
    assert "NOT an official" in body["note"]
    assert body["count"] == 0


def test_views_404_for_unknown_investigation(client):
    assert client.get("/investigments/INV-NOPE/conflicts", headers=INVESTIGATOR).status_code == 404
    assert client.get("/investigments/INV-NOPE/audit", headers=AUDITOR).status_code == 404
    assert client.get("/investments/INV-NOPE/llm-shadows", headers=INVESTIGATOR).status_code in (404, 405)


def test_dashboard_uses_api_only():
    text = Path(__file__).resolve().parents[2].joinpath("frontend", "app.py").read_text(
        encoding="utf-8")
    for forbidden in ("session_scope", "from pharmaguard.storage", "sqlite3"):
        assert forbidden not in text, f"dashboard must not access DB directly: {forbidden}"
    for view in ("Material Conflicts", "Audit Trail", "LLM Shadow Inspection",
                 "Evidence Sufficiency", "Retrieval Results & Provenance",
                 "Document & Evidence Explorer", "SOP Consistency", "Human Review & Approval"):
        assert view in text, view
