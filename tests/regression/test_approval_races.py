"""Real concurrent approval races over HTTP (uvicorn in-process, temp DB)."""
from __future__ import annotations

import socket
import threading
import time
from typing import Callable, Dict, Tuple

import httpx
import pytest
import uvicorn
from sqlalchemy import text

from pharmaguard.main import app as fastapi_app
from pharmaguard.storage.sqlite import session_scope

INVESTIGATOR = {"X-Actor-Id": "inv@x", "X-Actor-Role": "qa_investigator"}
APPROVER = {"X-Actor-Id": "qa-a@x", "X-Actor-Role": "qa_approver"}
APPROVER2 = {"X-Actor-Id": "qa-b@x", "X-Actor-Role": "qa_approver"}
SYSTEM = {"X-Actor-Id": "agent", "X-Actor-Role": "system"}

STAGES = ["run-analysis", "run-retrieval", "run-historical", "run-timeline",
          "run-rca", "run-verify", "run-capa", "run-sop-consistency", "run-report"]


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture(scope="module")
def server():
    port = _free_port()
    srv = uvicorn.Server(uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    for _ in range(200):
        if srv.started:
            break
        time.sleep(0.05)
    else:  # pragma: no cover
        pytest.skip("server did not start")
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True
    thread.join(timeout=5)


def _client() -> httpx.Client:
    return httpx.Client(timeout=120)


def _to_human_review(base: str) -> str:
    with _client() as c:
        up = c.post(base + "/documents", files={
            "file": ("note.txt", b"Deviation: T-101 reported 28.4 C; limit 25.0 C. Monitoring complete.",
                     "text/plain")}, headers=INVESTIGATOR)
        assert up.status_code == 200, up.text
        doc = up.json()["document_id"]
        r = c.post(base + "/investigments", json={
            "title": "race", "description": "synthetic", "priority": 3, "document_ids": [doc]},
            headers=INVESTIGATOR)
        inv = r.json()["investigation_id"]
        c.post(base + f"/investigments/{inv}/documents", json={"document_ids": [doc]}, headers=INVESTIGATOR)
        for stage in STAGES:
            assert c.post(base + f"/investigments/{inv}/{stage}", headers=INVESTIGATOR).status_code == 200
        assert c.post(base + f"/investigments/{inv}/submit-review", headers=INVESTIGATOR).status_code == 200
    return inv


def _race(fn_a: Callable[[], int], fn_b: Callable[[], int]) -> Tuple[int, int]:
    barrier = threading.Barrier(2)
    results: Dict[str, int] = {}

    def run(name: str, fn: Callable[[], int]) -> None:
        barrier.wait()
        results[name] = fn()

    threads = [threading.Thread(target=run, args=("a", fn_a)),
               threading.Thread(target=run, args=("b", fn_b))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results["a"], results["b"]


def _status(inv: str) -> str:
    with session_scope() as s:
        return str(s.execute(text("SELECT status FROM investigations WHERE investigation_id=:i"),
                            {"i": inv}).scalar())


def _terminal_audits(inv: str) -> int:
    with session_scope() as s:
        return int(s.execute(
            text("SELECT COUNT(*) FROM audit_events WHERE entity_id=:i AND "
                 "(action LIKE '%->approved' OR action LIKE '%->rejected' OR action LIKE '%->closed')"),
            {"i": inv}).scalar() or 0)


def test_approve_vs_reject_race(server):
    inv = _to_human_review(server)

    def approve() -> int:
        with _client() as c:
            return c.post(server + f"/investigments/{inv}/approve", headers=APPROVER).status_code

    def reject() -> int:
        with _client() as c:
            return c.post(server + f"/investigments/{inv}/reject", headers=APPROVER2).status_code

    a, b = _race(approve, reject)
    assert sorted([a, b]) == [200, 409], (a, b)
    assert _status(inv) in {"approved", "rejected"}
    assert _terminal_audits(inv) == 1


def test_concurrent_approve_same_idempotency_key(server):
    inv = _to_human_review(server)
    headers = {**APPROVER, "Idempotency-Key": "race-key-1"}

    def approve() -> int:
        with _client() as c:
            return c.post(server + f"/investigments/{inv}/approve", headers=headers).status_code

    a, b = _race(approve, approve)
    assert 200 in (a, b)
    assert {a, b} <= {200, 409}
    assert _status(inv) == "approved"
    assert _terminal_audits(inv) == 1


def test_close_twice_race(server):
    inv = _to_human_review(server)
    with _client() as c:
        assert c.post(server + f"/investigments/{inv}/approve", headers=APPROVER).status_code == 200

    def close() -> int:
        with _client() as c:
            return c.post(server + f"/investigments/{inv}/close", headers=APPROVER).status_code

    a, b = _race(close, close)
    assert sorted([a, b]) == [200, 409], (a, b)
    assert _status(inv) == "closed"
    assert _terminal_audits(inv) == 2  # approve + one close


def test_system_actor_cannot_win_approval_race(server):
    inv = _to_human_review(server)

    def system_approve() -> int:
        with _client() as c:
            return c.post(server + f"/investigments/{inv}/approve", headers=SYSTEM).status_code

    def human_approve() -> int:
        with _client() as c:
            return c.post(server + f"/investigments/{inv}/approve", headers=APPROVER).status_code

    a, b = _race(system_approve, human_approve)
    assert sorted([a, b]) == [200, 403], (a, b)
    assert _status(inv) == "approved"
    assert _terminal_audits(inv) == 1
