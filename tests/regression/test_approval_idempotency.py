"""Approval idempotency + concurrency contract (temporary DB)."""
from __future__ import annotations

import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from pharmaguard.main import app
from pharmaguard.storage.sqlite import session_scope

INVESTIGATOR = {"X-Actor-Id": "inv@x", "X-Actor-Role": "qa_investigator"}
APPROVER = {"X-Actor-Id": "qa-a@x", "X-Actor-Role": "qa_approver"}
APPROVER2 = {"X-Actor-Id": "qa-b@x", "X-Actor-Role": "qa_approver"}


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def _investigation_id(client: TestClient) -> str:
    # Associate a real document so the workflow can advance through the stages.
    up = client.post(
        "/documents",
        files={"file": ("note.txt", b"Deviation observed: T-101 reported 28.4 C; limit 25.0 C.",
                        "text/plain")},
        headers=INVESTIGATOR,
    )
    assert up.status_code == 200, up.text
    doc_id = up.json()["document_id"]
    r = client.post("/investigments", json={
        "title": "Idempotency test", "description": "synthetic", "priority": 3,
        "document_ids": [doc_id],
    }, headers=INVESTIGATOR)
    assert r.status_code == 200, r.text
    inv_id = r.json()["investigation_id"]
    r = client.post(f"/investigments/{inv_id}/documents",
                    json={"document_ids": [doc_id]}, headers=INVESTIGATOR)
    assert r.status_code == 200, r.text
    return inv_id


def _to_human_review(client: TestClient, inv_id: str) -> None:
    # Move the investigation to HUMAN_REVIEW via the real state machine.
    stages = ["run-analysis", "run-retrieval", "run-historical", "run-timeline",
              "run-rca", "run-verify", "run-capa", "run-sop-consistency", "run-report"]
    for stage in stages:
        r = client.post(f"/investigments/{inv_id}/{stage}", headers=INVESTIGATOR)
        assert r.status_code == 200, (stage, r.text)
    r = client.post(f"/investigments/{inv_id}/submit-review", headers=INVESTIGATOR)
    assert r.status_code == 200, r.text


def _audit_count(inv_id: str, action: str) -> int:
    with session_scope() as s:
        return int(s.execute(
            text("SELECT COUNT(*) FROM audit_events WHERE entity_id=:e AND action=:a"),
            {"e": inv_id, "a": action},
        ).scalar() or 0)


def test_same_key_same_request_returns_prior_result(client):
    inv_id = _investigation_id(client)
    _to_human_review(client, inv_id)
    headers = {**APPROVER, "Idempotency-Key": "approve-1"}
    first = client.post(f"/investigments/{inv_id}/approve", headers=headers)
    assert first.status_code == 200, first.text
    second = client.post(f"/investigments/{inv_id}/approve", headers=headers)
    assert second.status_code == 200
    assert second.json()["status"] == first.json()["status"] == "approved"
    assert _audit_count(inv_id, "investigation_transition:human_review->approved") == 1


def test_same_key_different_request_conflicts(client):
    inv_id = _investigation_id(client)
    _to_human_review(client, inv_id)
    headers = {**APPROVER, "Idempotency-Key": "approve-x"}
    assert client.post(f"/investigments/{inv_id}/approve", headers=headers).status_code == 200
    # Same key, same actor, but different operation -> different request identity.
    r = client.post(f"/investigments/{inv_id}/reject", headers=headers)
    assert r.status_code in (409, 403), r.text


def test_different_actor_cannot_replay_key(client):
    inv_id = _investigation_id(client)
    _to_human_review(client, inv_id)
    assert client.post(f"/investigments/{inv_id}/approve",
                       headers={**APPROVER, "Idempotency-Key": "shared"}).status_code == 200
    r = client.post(f"/investigments/{inv_id}/approve",
                    headers={**APPROVER2, "Idempotency-Key": "shared"})
    assert r.status_code == 409


def test_close_with_key_is_not_duplicated(client):
    inv_id = _investigation_id(client)
    _to_human_review(client, inv_id)
    assert client.post(f"/investigments/{inv_id}/approve", headers=APPROVER).status_code == 200
    headers = {**APPROVER, "Idempotency-Key": "close-1"}
    first = client.post(f"/investigments/{inv_id}/close", headers=headers)
    second = client.post(f"/investigments/{inv_id}/close", headers=headers)
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["status"] == second.json()["status"] == "closed"
    assert _audit_count(inv_id, "investigation_transition:approved->closed") == 1


def test_concurrent_approvals_only_one_transition(client):
    inv_id = _investigation_id(client)
    _to_human_review(client, inv_id)
    results = []

    def do_approve(actor):
        r = client.post(f"/investigments/{inv_id}/approve", headers=actor)
        results.append(r.status_code)

    threads = [threading.Thread(target=do_approve, args=(APPROVER,)),
               threading.Thread(target=do_approve, args=(APPROVER2,))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results.count(200) == 1, results
    assert _audit_count(inv_id, "investigation_transition:human_review->approved") == 1


def test_ai_actor_never_gets_idempotent_success(client):
    inv_id = _investigation_id(client)
    _to_human_review(client, inv_id)
    r = client.post(f"/investigments/{inv_id}/approve",
                    headers={"X-Actor-Id": "agent", "X-Actor-Role": "system",
                             "Idempotency-Key": "ai-1"})
    assert r.status_code == 403
    with session_scope() as s:
        status = s.execute(text("SELECT status FROM investigations WHERE investigation_id=:i"),
                           {"i": inv_id}).scalar()
    assert status == "human_review"
