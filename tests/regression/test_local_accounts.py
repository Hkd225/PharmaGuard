"""Pilot local-account authentication (server-authoritative roles)."""
from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from pharmaguard.api.auth import hash_password, issue_token, validate_token
from pharmaguard.domain.settings import get_settings
from pharmaguard.main import app
from pharmaguard.storage.sqlite import session_scope, upsert_local_user

PASSWORD = "correct horse battery staple"


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth_configured(monkeypatch, db_session):
    settings = get_settings()
    monkeypatch.setattr(settings, "auth_secret", "unit-test-secret")
    monkeypatch.setattr(settings, "auth_mode", "token")
    monkeypatch.setattr(settings, "auth_issuer", "pharmaguard")
    with session_scope() as s:
        upsert_local_user(s, "inv.user", hash_password(PASSWORD), "qa_investigator")
        upsert_local_user(s, "appr.user", hash_password(PASSWORD), "qa_approver")
        upsert_local_user(s, "off.user", hash_password(PASSWORD), "qa_auditor", disabled=True)
    return settings


def _login(client, username, password):
    return client.post("/auth/login", json={"username": username, "password": password})


def test_login_success_returns_token_with_db_role(client, auth_configured):
    r = _login(client, "appr.user", PASSWORD)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["token_type"] == "bearer" and body["role"] == "qa_approver"
    claims = validate_token(body["access_token"], auth_configured.auth_secret, auth_configured.auth_issuer)
    assert claims["role"] == "qa_approver" and claims["sub"] == "appr.user"


def test_wrong_password_rejected(client, auth_configured):
    assert _login(client, "inv.user", "wrong password").status_code == 401


def test_unknown_and_disabled_user_have_same_response(client, auth_configured):
    unknown = _login(client, "ghost", PASSWORD)
    disabled = _login(client, "off.user", PASSWORD)
    assert unknown.status_code == disabled.status_code == 401
    assert unknown.json()["detail"] == disabled.json()["detail"]


def test_login_requires_configured_secret(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "auth_secret", None)
    r = _login(client, "anyone", "anything")
    assert r.status_code == 503


def test_token_grants_only_its_db_role_and_ignores_headers(client, auth_configured):
    token = _login(client, "inv.user", PASSWORD).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}", "X-Actor-Id": "attacker",
               "X-Actor-Role": "qa_approver"}
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["role"] == "qa_investigator"
    assert me.json()["actor_id"] == "inv.user"
    # A protected read works.
    assert client.get("/investigments", headers=headers).status_code == 200


def test_expired_token_rejected(client, auth_configured):
    token = issue_token({"sub": "inv.user", "role": "qa_investigator", "exp": time.time() - 5},
                        auth_configured.auth_secret, auth_configured.auth_issuer)
    r = client.get("/investigments", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_missing_token_in_token_mode(client, auth_configured):
    assert client.get("/investigments").status_code == 401


def test_password_hash_is_salted_and_verifiable():
    from pharmaguard.api.auth import verify_password
    a = hash_password(PASSWORD)
    b = hash_password(PASSWORD)
    assert a != b  # random salt
    assert verify_password(a, PASSWORD) and verify_password(b, PASSWORD)
    assert not verify_password(a, "wrong")
    assert not verify_password("garbage", PASSWORD)
