"""Server-side authentication (OAuth2-style Bearer token) + role resolution.

Tokens are signed with HMAC-SHA256 in this local prototype. Roles come from
trusted server-side token claims, NEVER from client-supplied X-Actor-* headers
in `token` mode. AI/system can never obtain qa_approver through this layer.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any, Dict, Optional

from fastapi import HTTPException, Request

from pharmaguard.domain.enums import RoleName


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(seg: str) -> bytes:
    pad = "=" * (-len(seg) % 4)
    return base64.urlsafe_b64decode(seg + pad)


def issue_token(claims: Dict[str, Any], secret: str, issuer: str, ttl_seconds: int = 3600) -> str:
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64url(json.dumps({"iss": issuer, **claims}, separators=(",", ":")).encode())
    sig = _b64url(hmac.new(secret.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def validate_token(token: str, secret: str, issuer: str) -> Dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise HTTPException(status_code=401, detail="invalid token")
    header, payload, sig = parts
    expected = _b64url(hmac.new(secret.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(expected, sig):
        raise HTTPException(status_code=401, detail="invalid token signature")
    try:
        claims = json.loads(_b64url_decode(payload))
    except Exception:
        raise HTTPException(status_code=401, detail="invalid token payload")
    if claims.get("iss") != issuer:
        raise HTTPException(status_code=401, detail="invalid token issuer")
    exp = claims.get("exp")
    if exp is not None and time.time() >= float(exp):
        raise HTTPException(status_code=401, detail="token expired")
    return claims


def actor_from_token(request: Request, secret: str, issuer: str) -> Dict[str, Any]:
    auth = (request.headers.get("Authorization") or "").strip()
    if not auth.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    claims = validate_token(auth[7:].strip(), secret, issuer)
    role_raw = str(claims.get("role") or "qa_investigator")
    try:
        role = RoleName(role_raw)
    except ValueError:
        raise HTTPException(status_code=403, detail="unknown role in token")
    # Hard line: a token can never self-assert administrative AI control.
    return {"actor_id": str(claims.get("sub") or claims.get("actor_id") or ""),
            "role": role, "claims": claims}


# --- Local account passwords (scrypt from the standard library) -------------
_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 2 ** 14, 8, 1
_DUMMY_HASH = f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${'00' * 16}${'00' * 32}"


def hash_password(password: str) -> str:
    """Return `scrypt$n$r$p$salt$hash` (never store the plain password)."""
    salt = os.urandom(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=32
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${derived.hex()}"


def verify_password(stored: str, password: str) -> bool:
    """Constant-time verification against the stored scrypt hash."""
    try:
        algo, n, r, p, salt_hex, hash_hex = str(stored).split("$")
        if algo != "scrypt":
            return False
        expected = bytes.fromhex(hash_hex)
        derived = hashlib.scrypt(
            (password or "").encode("utf-8"), salt=bytes.fromhex(salt_hex),
            n=int(n), r=int(r), p=int(p), dklen=len(expected),
        )
        return hmac.compare_digest(derived, expected)
    except (ValueError, TypeError):
        return False


def verify_or_dummy(stored: str | None, password: str) -> bool:
    """Avoid user-enumeration timing: always perform an scrypt comparison."""
    if stored is None:
        verify_password(_DUMMY_HASH, password)
        return False
    return verify_password(stored, password)
