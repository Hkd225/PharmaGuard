"""OIDC BFF login flow (authorization code + PKCE + state + nonce).

Uses a controlled LOCAL test IdP with real /authorize and /token endpoints.
A real external provider is NOT configured, so live-provider acceptance
remains BLOCKED.
"""
from __future__ import annotations

import json
import socket
import threading
import time
from typing import Dict, Optional
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest
import uvicorn
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI, Form, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.testclient import TestClient

from pharmaguard.api.oidc_flow import COOKIE_NAME, reset_pending
from pharmaguard.api.oidc_auth import reset_oidc_verifier
from pharmaguard.domain.settings import get_settings
from pharmaguard.main import app as main_app
from pharmaguard.storage.sqlite import session_scope, upsert_external_identity

CLIENT_ID = "test-client"
CLIENT_SECRET = "test-client-secret-not-printed"


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class FullLocalIdP:
    """Test IdP with discovery, JWKS, /authorize (code) and /token (PKCE)."""

    def __init__(self) -> None:
        self.port = _free_port()
        self.issuer = f"http://127.0.0.1:{self.port}"
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key()))
        self.jwk.update({"kid": "k1", "use": "sig", "alg": "RS256"})
        self.codes: Dict[str, Dict[str, str]] = {}
        self.mint_nonce_override: Optional[str] = None
        self.used_codes: set = set()
        api = FastAPI()

        @api.get("/.well-known/openid-configuration")
        def discovery():
            return {"issuer": self.issuer,
                    "authorization_endpoint": self.issuer + "/authorize",
                    "token_endpoint": self.issuer + "/token",
                    "jwks_uri": self.issuer + "/jwks"}

        @api.get("/jwks")
        def jwks():
            return {"keys": [self.jwk]}

        @api.get("/authorize")
        def authorize(state: str = Query(""), nonce: str = Query(""),
                      code_challenge: str = Query(""), redirect_uri: str = Query("")):
            code = f"code-{len(self.codes) + 1}"
            self.codes[code] = {"nonce": nonce, "challenge": code_challenge,
                               "redirect_uri": redirect_uri, "sub": "oidc.user@example.com"}
            return RedirectResponse(f"{redirect_uri}?code={code}&state={state}", status_code=303)

        @api.post("/token")
        def token(request: Request, grant_type: str = Form(""), code: str = Form(""),
                  redirect_uri: str = Form(""), client_id: str = Form(""),
                  code_verifier: str = Form(""), client_secret: str = Form("")):
            basic = request.headers.get("authorization", "")
            if basic.lower().startswith("basic ") and not client_secret:
                import base64
                decoded = base64.b64decode(basic.split(" ", 1)[1]).decode().split(":", 1)
                client_id, client_secret = decoded[0], decoded[1]
            record = self.codes.get(code)
            if grant_type != "authorization_code" or record is None:
                return JSONResponse({"error": "invalid_grant"}, status_code=400)
            if code in self.used_codes:
                return JSONResponse({"error": "code_replayed"}, status_code=400)
            import base64, hashlib
            expected = base64.urlsafe_b64encode(
                hashlib.sha256(code_verifier.encode()).digest()).rstrip(b"=").decode()
            if expected != record["challenge"]:
                return JSONResponse({"error": "pkce_mismatch"}, status_code=400)
            if redirect_uri != record["redirect_uri"]:
                return JSONResponse({"error": "redirect_uri_mismatch"}, status_code=400)
            if client_id != CLIENT_ID or client_secret != CLIENT_SECRET:
                return JSONResponse({"error": "invalid_client"}, status_code=401)
            self.used_codes.add(code)
            now = int(time.time())
            claims = {"iss": self.issuer, "aud": CLIENT_ID, "sub": record["sub"],
                      "iat": now, "exp": now + 300, "tid": "tenant-1",
                      "nonce": self.mint_nonce_override or record["nonce"]}
            id_token = jwt.encode(claims, self.key, algorithm="RS256", headers={"kid": "k1"})
            return {"id_token": id_token, "access_token": "opaque", "token_type": "Bearer"}

        self.server = uvicorn.Server(uvicorn.Config(api, host="127.0.0.1", port=self.port, log_level="error"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        for _ in range(200):
            if self.server.started:
                break
            time.sleep(0.05)
        else:  # pragma: no cover
            pytest.skip("local IdP did not start")

    def stop(self) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=5)


@pytest.fixture(scope="module")
def idp():
    provider = FullLocalIdP()
    yield provider
    provider.stop()


@pytest.fixture()
def configured(idp, monkeypatch, db_session):
    settings = get_settings()
    monkeypatch.setattr(settings, "auth_mode", "oidc")
    monkeypatch.setattr(settings, "auth_secret", "unit-test-session-secret")
    monkeypatch.setattr(settings, "auth_issuer", "pharmaguard")
    monkeypatch.setattr(settings, "oidc_issuer", idp.issuer)
    monkeypatch.setattr(settings, "oidc_audience", CLIENT_ID)
    monkeypatch.setattr(settings, "oidc_client_id", CLIENT_ID)
    from pydantic import SecretStr
    monkeypatch.setattr(settings, "oidc_client_secret", SecretStr(CLIENT_SECRET))
    monkeypatch.setattr(settings, "oidc_redirect_uri", "http://testserver/auth/oidc/callback")
    monkeypatch.setattr(settings, "oidc_allowed_tenant_id", "tenant-1")
    monkeypatch.setattr(settings, "oidc_jwks_cache_seconds", 0)
    reset_oidc_verifier()
    reset_pending()
    with session_scope() as s:
        upsert_external_identity(s, idp.issuer, "oidc.user@example.com",
                                 "oidc.user", "qa_investigator")
    yield idp
    reset_oidc_verifier()
    reset_pending()


@pytest.fixture()
def client():
    with TestClient(main_app) as c:
        yield c


def _login(client) -> str:
    r = client.get("/auth/oidc/login", follow_redirects=False)
    assert r.status_code == 307
    return r.headers["location"]


def _authorize(location: str) -> str:
    """Follow the real IdP /authorize over HTTP; return the app callback path."""
    r = httpx.get(location, follow_redirects=False, timeout=10)
    assert r.status_code == 303, r.text
    parsed = urlparse(r.headers["location"])
    return parsed.path + ("?" + parsed.query if parsed.query else "")


def _login_callback(client):
    return client.get(_authorize(_login(client)), follow_redirects=False)


def test_full_login_sets_session_cookie(idp, configured, client):
    r = _login_callback(client)
    assert r.status_code == 303, r.text
    assert r.headers["location"] == "/app"
    cookie = r.cookies.get(COOKIE_NAME)
    assert cookie
    client.cookies.set(COOKIE_NAME, cookie)
    me = client.get("/auth/me")
    assert me.status_code == 200, me.text
    assert me.json() == {"actor_id": "oidc.user", "role": "qa_investigator", "source": "session"}


def test_pkce_and_state_parameters_present(idp, configured, client):
    query = parse_qs(urlparse(_login(client)).query)
    assert query["code_challenge_method"] == ["S256"]
    assert len(query["code_challenge"][0]) >= 43
    assert query["state"][0] and query["nonce"][0]
    assert query["redirect_uri"] == ["http://testserver/auth/oidc/callback"]


def test_wrong_state_rejected(idp, configured, client):
    _login(client)
    r = client.get("/auth/oidc/callback?code=code-x&state=forged", follow_redirects=False)
    assert r.status_code == 401


def test_replayed_state_rejected(idp, configured, client):
    callback_url = _authorize(_login(client))
    assert client.get(callback_url, follow_redirects=False).status_code == 303
    assert client.get(callback_url, follow_redirects=False).status_code == 401


def test_code_replay_rejected(idp, configured, client):
    # First use consumes the code; a fresh state with the same code must fail.
    callback_url = _authorize(_login(client))
    assert client.get(callback_url, follow_redirects=False).status_code == 303
    callback2 = _authorize(_login(client))
    reused = callback2.replace(parse_qs(urlparse(callback2).query)["code"][0],
                               parse_qs(urlparse(callback_url).query)["code"][0])
    r = client.get(reused, follow_redirects=False)
    assert r.status_code == 401


def test_pkce_mismatch_rejected(idp, configured, client, monkeypatch):
    # Corrupt the stored verifier so the challenge no longer matches.
    from pharmaguard.api import oidc_flow
    location = _login(client)
    with oidc_flow._lock:
        for entry in oidc_flow._pending.values():
            entry["verifier"] = "wrong-verifier-" + "x" * 50
    callback_url = _authorize(location)
    assert client.get(callback_url, follow_redirects=False).status_code == 401


def test_nonce_mismatch_rejected(idp, configured, client):
    idp.mint_nonce_override = "different-nonce"
    try:
        location = _login(client)
        callback_url = _authorize(location)
        r = client.get(callback_url, follow_redirects=False)
        assert r.status_code == 401
        assert "nonce" in r.json()["detail"].lower()
    finally:
        idp.mint_nonce_override = None


def test_unlinked_external_identity_rejected(idp, configured, client):
    with session_scope() as s:
        from pharmaguard.storage.sqlite import ORMExternalIdentity
        s.query(ORMExternalIdentity).delete()
    location = _login(client)
    callback_url = _authorize(location)
    r = client.get(callback_url, follow_redirects=False)
    assert r.status_code == 403
    assert "not linked" in r.json()["detail"]


def test_disabled_internal_account_rejected(idp, configured, client):
    with session_scope() as s:
        upsert_external_identity(s, idp.issuer, "oidc.user@example.com",
                                 "oidc.user", "qa_investigator", disabled=True)
    location = _login(client)
    callback_url = _authorize(location)
    assert client.get(callback_url, follow_redirects=False).status_code == 403


def test_unapproved_tenant_rejected(idp, configured, client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "oidc_allowed_tenant_id", "tenant-OTHER")
    location = _login(client)
    callback_url = _authorize(location)
    r = client.get(callback_url, follow_redirects=False)
    assert r.status_code == 403
    assert "tenant" in r.json()["detail"]


def test_session_cookie_is_httponly(idp, configured, client):
    location = _login(client)
    callback_url = _authorize(location)
    r = client.get(callback_url, follow_redirects=False)
    set_cookie = r.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie and "samesite=lax" in set_cookie


def test_logout_clears_cookie(idp, configured, client):
    location = _login(client)
    callback_url = _authorize(location)
    r = client.get(callback_url, follow_redirects=False)
    client.cookies.set(COOKIE_NAME, r.cookies.get(COOKIE_NAME))
    assert client.get("/auth/me").status_code == 200
    assert client.post("/auth/oidc/logout").status_code == 200
    client.cookies.clear()
    assert client.get("/auth/me").status_code == 401


def test_expired_session_rejected(idp, configured, client):
    from pharmaguard.api.auth import issue_token
    expired = issue_token({"sub": "oidc.user", "role": "qa_investigator", "exp": time.time() - 10},
                          "unit-test-session-secret", "pharmaguard")
    client.cookies.set(COOKIE_NAME, expired)
    assert client.get("/auth/me").status_code == 401


def test_frontend_cannot_escalate_role(idp, configured, client):
    location = _login(client)
    callback_url = _authorize(location)
    r = client.get(callback_url, follow_redirects=False)
    client.cookies.set(COOKIE_NAME, r.cookies.get(COOKIE_NAME))
    me = client.get("/auth/me", headers={"X-Actor-Role": "qa_approver", "X-Actor-Id": "attacker"})
    assert me.json()["role"] == "qa_investigator"
    assert me.json()["actor_id"] == "oidc.user"


def _session_client(idp, configured, client):
    r = _login_callback(client)
    client.cookies.set(COOKIE_NAME, r.cookies.get(COOKIE_NAME))
    client.cookies.set("pg_csrf", r.cookies.get("pg_csrf"))
    return r


def test_csrf_required_for_cookie_mutations(idp, configured, client):
    r = _session_client(idp, configured, client)
    assert r.cookies.get("pg_csrf")
    csrf = r.cookies.get("pg_csrf")
    body = {"title": "csrf", "description": "synthetic", "priority": 3}
    denied = client.post("/investigments", json=body)
    assert denied.status_code == 403
    assert "CSRF" in denied.json()["detail"]
    wrong = client.post("/investigments", json=body, headers={"X-CSRF-Token": "wrong"})
    assert wrong.status_code == 403
    allowed = client.post("/investigments", json=body, headers={"X-CSRF-Token": csrf})
    assert allowed.status_code == 200, allowed.text


def test_bearer_requests_do_not_require_csrf(idp, configured, client):
    # No pg_session cookie: the CSRF guard must not interfere.
    r = client.post("/investigments", json={"title": "bearer", "description": "synthetic", "priority": 3},
                    headers={"X-Actor-Id": "x", "X-Actor-Role": "qa_investigator"})
    assert r.status_code in (200, 401, 403)  # never 403 from the CSRF guard
    if r.status_code == 403:
        assert "CSRF" not in r.text


def test_client_secret_file_is_supported(idp, configured, client, monkeypatch, tmp_path):
    from pydantic import SecretStr
    settings = get_settings()
    secret_file = tmp_path / "entra_client_secret.txt"
    secret_file.write_text(CLIENT_SECRET, encoding="utf-8")
    monkeypatch.setattr(settings, "oidc_client_secret", None)
    monkeypatch.setattr(settings, "oidc_client_secret_file", secret_file)
    r = _login_callback(client)
    assert r.status_code == 303, r.text
    assert settings.oidc_client_secret is None  # never exposed as a value
