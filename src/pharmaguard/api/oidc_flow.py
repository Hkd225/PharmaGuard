"""OIDC Authorization Code + PKCE (BFF) login flow.

Transaction state (state, nonce, PKCE verifier) is kept server-side in a
single-process store with TTL; the callback consumes it once. The client
secret and tokens never reach the browser.
"""
from __future__ import annotations

import base64
from pathlib import Path
import hashlib
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Dict, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from ..domain.enums import RoleName
from ..domain.settings import get_settings
from ..storage.sqlite import get_external_identity, session_scope
from .auth import issue_token, validate_token
from .oidc_auth import get_oidc_verifier

COOKIE_NAME = "pg_session"
CSRF_COOKIE = "pg_csrf"
PENDING_TTL_SECONDS = 600

router = APIRouter(prefix="/auth/oidc", tags=["auth"])

_lock = threading.Lock()
_pending: Dict[str, Dict[str, object]] = {}


def reset_pending() -> None:
    """Clear pending transactions (tests)."""
    with _lock:
        _pending.clear()


def _prune() -> None:
    now = time.time()
    for key in [k for k, v in _pending.items() if float(v["created_at"]) + PENDING_TTL_SECONDS < now]:
        del _pending[key]


def _pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _redirect_uri(request: Request) -> str:
    configured = get_settings().oidc_redirect_uri
    return configured or str(request.url_for("oidc_callback"))


@router.get("/login")
def oidc_login(request: Request):
    settings = get_settings()
    discovery = get_oidc_verifier().discovery()
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    with _lock:
        _prune()
        _pending[state] = {
            "nonce": nonce, "verifier": verifier,
            "redirect_uri": _redirect_uri(request), "created_at": time.time(),
        }
    params = {
        "response_type": "code",
        "client_id": settings.oidc_client_id or "",
        "redirect_uri": _redirect_uri(request),
        "scope": "openid profile email",
        "state": state,
        "nonce": nonce,
        "code_challenge": _pkce_challenge(verifier),
        "code_challenge_method": "S256",
    }
    endpoint = discovery.get("authorization_endpoint")
    if not endpoint:
        raise HTTPException(status_code=503, detail="IdP discovery has no authorization_endpoint")
    query = "&".join(f"{k}={__import__('urllib.parse').parse.quote(str(v), safe='')}" for k, v in params.items())
    return RedirectResponse(url=f"{endpoint}?{query}", status_code=307)


@router.get("/callback", name="oidc_callback")
def oidc_callback(request: Request, code: str = "", state: str = "", error: str = ""):
    settings = get_settings()
    if error:
        raise HTTPException(status_code=401, detail=f"IdP returned error: {error}")
    if not state or not code:
        raise HTTPException(status_code=400, detail="missing state or code")
    with _lock:
        _prune()
        pending = _pending.pop(state, None)  # one-time use: prevents state/code replay
    if pending is None:
        raise HTTPException(status_code=401, detail="invalid or already used state")
    if pending["redirect_uri"] != _redirect_uri(request):
        raise HTTPException(status_code=401, detail="redirect URI mismatch")

    import httpx

    discovery = get_oidc_verifier().discovery()
    token_endpoint = discovery.get("token_endpoint")
    if not token_endpoint:
        raise HTTPException(status_code=503, detail="IdP discovery has no token_endpoint")
    form = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": pending["redirect_uri"],
        "client_id": settings.oidc_client_id or "",
        "code_verifier": pending["verifier"],
    }
    auth = None
    secret = None
    if settings.oidc_client_secret is not None:
        secret = settings.oidc_client_secret.get_secret_value()
    elif settings.oidc_client_secret_file and Path(settings.oidc_client_secret_file).is_file():
        secret = Path(settings.oidc_client_secret_file).read_text(encoding="utf-8").strip()
    if secret:
        # Basic auth header is only used server->IdP; never sent to the browser.
        auth = (settings.oidc_client_id or "", secret)
    try:
        with httpx.Client(timeout=15.0) as client:
            response = client.post(token_endpoint, data=form, auth=auth)
            response.raise_for_status()
            tokens = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=401, detail=f"token exchange failed: {type(exc).__name__}") from exc

    id_token = tokens.get("id_token")
    if not id_token:
        raise HTTPException(status_code=401, detail="IdP returned no id_token")
    try:
        claims = get_oidc_verifier().verify(id_token, nonce=str(pending["nonce"]))
    except Exception as exc:  # OIDCError
        raise HTTPException(status_code=401, detail=f"id_token rejected: {exc}") from exc

    tenant = str(claims.get("tid") or "")
    if settings.oidc_allowed_tenant_id and tenant != settings.oidc_allowed_tenant_id:
        raise HTTPException(status_code=403, detail="tenant not allowed")

    issuer = str(claims.get("iss"))
    subject = str(claims.get("sub"))
    with session_scope() as session:
        identity = get_external_identity(session, issuer, subject)
        if identity is None:
            raise HTTPException(
                status_code=403,
                detail="external identity is not linked to an internal account",
            )
        if identity.disabled:
            raise HTTPException(status_code=403, detail="internal account is disabled")
        username, role = identity.username, identity.role

    session_token = issue_token(
        {"sub": username, "role": role, "exp": time.time() + settings.auth_token_ttl_seconds},
        settings.auth_secret or "",
        settings.auth_issuer,
    )
    response = RedirectResponse(url="/app", status_code=303)
    secure = not str(request.base_url).startswith("http://127.0.0.1")
    response.set_cookie(
        COOKIE_NAME,
        session_token,
        httponly=True,
        samesite="lax",
        secure=secure,
        max_age=settings.auth_token_ttl_seconds,
    )
    # Double-submit CSRF token: readable by the SPA, required on mutating requests.
    response.set_cookie(
        CSRF_COOKIE,
        secrets.token_urlsafe(32),
        httponly=False,
        samesite="lax",
        secure=secure,
        max_age=settings.auth_token_ttl_seconds,
    )
    return response


@router.post("/logout")
def oidc_logout():
    from fastapi.responses import JSONResponse

    response = JSONResponse({"status": "logged_out"})
    response.delete_cookie(COOKIE_NAME)
    response.delete_cookie(CSRF_COOKIE)
    return response


def session_from_cookie(request: Request) -> Optional[Dict[str, object]]:
    """Validate the browser session cookie (HS256, HttpOnly)."""
    raw = request.cookies.get(COOKIE_NAME)
    if not raw:
        return None
    settings = get_settings()
    try:
        claims = validate_token(raw, settings.auth_secret or "", settings.auth_issuer)
    except HTTPException:
        return None
    role_raw = str(claims.get("role") or "")
    try:
        role = RoleName(role_raw)
    except ValueError:
        return None
    return {"actor_id": str(claims.get("sub") or ""), "role": role}
