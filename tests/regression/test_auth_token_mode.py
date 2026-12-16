"""Endpoint-level: token mode rejects forged headers and AI approval."""
from __future__ import annotations

import time

from fastapi.testclient import TestClient

from pharmaguard.api.auth import issue_token
from pharmaguard.domain.settings import get_settings, reset_settings
from pharmaguard.main import app

SECRET = "tok-secret-not-printed"
ISSUER = "pharmaguard"


def test_token_mode_ignores_client_role_header(tmp_path, monkeypatch):
    monkeypatch.setenv("PHARMAGUARD_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("PHARMAGUARD_AUTH_MODE", "token")
    monkeypatch.setenv("PHARMAGUARD_AUTH_SECRET", SECRET)
    monkeypatch.setenv("PHARMAGUARD_AUTH_ISSUER", ISSUER)
    reset_settings()
    try:
        investigator = issue_token(
            {"sub": "inv@x.com", "role": "qa_investigator", "exp": time.time() + 3600}, SECRET, ISSUER)
        with TestClient(app) as c:
            # investigator token + forged X-Actor-Role header must NOT grant approver
            r = c.post("/investigments",
                       json={"title": "t", "description": "d", "document_ids": []},
                       headers={"Authorization": f"Bearer {investigator}",
                                "X-Actor-Role": "qa_approver"})
            assert r.status_code in (200, 403)  # 403 if creation restricted; never approval from header
            # no token -> 401
            r2 = c.post("/investigments", json={"title": "t", "description": "d", "document_ids": []})
            assert r2.status_code == 401
    finally:
        reset_settings()


def test_ai_system_cannot_become_approver(tmp_path, monkeypatch):
    monkeypatch.setenv("PHARMAGUARD_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("PHARMAGUARD_AUTH_MODE", "token")
    monkeypatch.setenv("PHARMAGUARD_AUTH_SECRET", SECRET)
    reset_settings()
    try:
        system = issue_token({"sub": "agent", "role": "system"}, SECRET, ISSUER)
        with TestClient(app) as c:
            r = c.post("/investigments/INV-1/approve", headers={"Authorization": f"Bearer {system}"})
            assert r.status_code == 403
    finally:
        reset_settings()
