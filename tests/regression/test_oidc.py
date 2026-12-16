"""OIDC protocol tests against a LOCAL test identity provider.

This is NOT a real external IdP integration: the provider is a controlled
FastAPI app started in-process. Real-provider integration stays NOT MEASURED.
"""
from __future__ import annotations

import json
import socket
import threading
import time
from typing import Any, Dict, Optional

import pytest

jwt = pytest.importorskip("jwt", reason="requires the oidc extra (pyjwt[crypto])")
import uvicorn
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient

from pharmaguard.api.oidc_auth import reset_oidc_verifier
from pharmaguard.domain.settings import get_settings
from pharmaguard.main import app as main_app


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _make_key(kid: str):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    jwk.update({"kid": kid, "use": "sig", "alg": "RS256"})
    return key, jwk


class LocalIdP:
    """Minimal OIDC provider for protocol tests (discovery + JWKS + minting)."""

    def __init__(self) -> None:
        self.port = _free_port()
        self.issuer = f"http://127.0.0.1:{self.port}"
        self.keys: Dict[str, Any] = {}
        self.jwks: Dict[str, Dict] = {}
        self.discovery_issuer = self.issuer
        self.add_key("key-1")
        app = FastAPI()

        @app.get("/.well-known/openid-configuration")
        def discovery() -> Dict[str, str]:
            return {"issuer": self.discovery_issuer, "jwks_uri": self.issuer + "/jwks"}

        @app.get("/jwks")
        def jwks() -> Dict[str, Any]:
            return {"keys": list(self.jwks.values())}

        self.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="error"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        for _ in range(200):
            if self.server.started:
                break
            time.sleep(0.05)
        else:  # pragma: no cover
            pytest.skip("local IdP did not start")

    def add_key(self, kid: str) -> None:
        key, jwk = _make_key(kid)
        self.keys[kid] = key
        self.jwks[kid] = jwk

    def remove_key(self, kid: str) -> None:
        self.keys.pop(kid, None)
        self.jwks.pop(kid, None)

    def mint(self, *, kid: str = "key-1", sub: str = "qa.user@example.com",
             role: str = "investigator", aud: str = "pharmaguard",
             iss: Optional[str] = None, exp: Optional[int] = None,
             alg: str = "RS256") -> str:
        now = int(time.time())
        claims = {"sub": sub, "role": role, "aud": aud, "iss": iss or self.issuer,
                  "iat": now, "exp": exp if exp is not None else now + 300}
        if alg == "HS256":
            return jwt.encode(claims, "insecure-test-secret", algorithm="HS256", headers={"kid": kid})
        return jwt.encode(claims, self.keys[kid], algorithm="RS256", headers={"kid": kid})

    def stop(self) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=5)


@pytest.fixture(scope="module")
def idp():
    provider = LocalIdP()
    yield provider
    provider.stop()


@pytest.fixture()
def oidc_configured(idp, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "auth_mode", "oidc")
    monkeypatch.setattr(settings, "oidc_issuer", idp.issuer)
    monkeypatch.setattr(settings, "oidc_audience", "pharmaguard")
    monkeypatch.setattr(settings, "oidc_role_claim", "role")
    monkeypatch.setattr(settings, "oidc_role_map",
                        json.dumps({"investigator": "qa_investigator",
                                    "quality_lead": "qa_approver",
                                    "agent": "system"}))
    monkeypatch.setattr(settings, "oidc_default_role", "qa_investigator")
    monkeypatch.setattr(settings, "oidc_jwks_cache_seconds", 0)
    reset_oidc_verifier()
    yield idp
    reset_oidc_verifier()


@pytest.fixture()
def client():
    with TestClient(main_app) as c:
        yield c


def _auth(token: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-Actor-Id": "forged",
            "X-Actor-Role": "qa_approver"}


def test_valid_token_role_mapping(idp, oidc_configured, client):
    token = idp.mint(role="investigator")
    r = client.get("/auth/me", headers=_auth(token))
    assert r.status_code == 200, r.text
    assert r.json()["role"] == "qa_investigator"
    assert r.json()["actor_id"] == "qa.user@example.com"
    assert r.json()["source"] == "oidc"


def test_forged_headers_ignored_in_oidc_mode(idp, oidc_configured, client):
    token = idp.mint(role="investigator")
    r = client.get("/auth/me", headers=_auth(token))
    assert r.json()["role"] == "qa_investigator"  # header said qa_approver


def test_invalid_signature_rejected(idp, oidc_configured, client):
    idp.add_key("key-other")
    token = idp.mint(kid="key-other")  # signed with a key not in JWKS
    idp.remove_key("key-other")
    r = client.get("/auth/me", headers=_auth(token))
    assert r.status_code == 401


def test_expired_token_rejected(idp, oidc_configured, client):
    token = idp.mint(exp=int(time.time()) - 600)
    assert client.get("/auth/me", headers=_auth(token)).status_code == 401


def test_wrong_issuer_rejected(idp, oidc_configured, client):
    token = idp.mint(iss="http://evil.example")
    assert client.get("/auth/me", headers=_auth(token)).status_code == 401


def test_wrong_audience_rejected(idp, oidc_configured, client):
    token = idp.mint(aud="other-api")
    assert client.get("/auth/me", headers=_auth(token)).status_code == 401


def test_key_rotation_is_handled(idp, oidc_configured, client):
    idp.add_key("key-2")
    token = idp.mint(kid="key-2")
    r = client.get("/auth/me", headers=_auth(token))
    assert r.status_code == 200, r.text


def test_unknown_kid_rejected(idp, oidc_configured, client):
    idp.add_key("key-3")
    token = idp.mint(kid="key-3")
    idp.remove_key("key-3")
    assert client.get("/auth/me", headers=_auth(token)).status_code == 401


def test_algorithm_not_allowed(idp, oidc_configured, client):
    token = idp.mint(alg="HS256")
    r = client.get("/auth/me", headers=_auth(token))
    assert r.status_code == 401
    assert "algorithm" in r.json()["detail"].lower()


def test_missing_token_rejected(oidc_configured, client):
    assert client.get("/auth/me").status_code == 401


def test_oidc_role_cannot_bypass_human_approval(idp, oidc_configured, client):
    investigator = idp.mint(role="investigator")
    r = client.post("/investigments/INV-NOPE/approve", headers=_auth(investigator))
    assert r.status_code == 403
    agent = idp.mint(role="agent")
    r = client.post("/investigments/INV-NOPE/approve", headers=_auth(agent))
    assert r.status_code == 403
    approver = idp.mint(role="quality_lead")
    r = client.post("/investigments/INV-NOPE/approve", headers=_auth(approver))
    assert r.status_code == 404  # RBAC passed, resource missing


def test_discovery_issuer_mismatch(idp, oidc_configured, client):
    idp.discovery_issuer = "http://wrong.example"
    try:
        token = idp.mint()
        r = client.get("/auth/me", headers=_auth(token))
        assert r.status_code == 401
    finally:
        idp.discovery_issuer = idp.issuer
