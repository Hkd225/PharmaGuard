"""Provider-neutral OIDC access-token verification (RS256 via JWKS).

Uses OpenID Connect discovery, cached JWKS with key-rotation refresh, and an
algorithm allowlist. Requires the optional ``oidc`` extra (pyjwt[crypto]).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import httpx


class OIDCError(RuntimeError):
    """Sanitized OIDC failure (never includes the raw token)."""


@dataclass
class OIDCConfig:
    issuer: str
    audience: Optional[str] = None
    role_claim: str = "role"
    role_map: Dict[str, str] = field(default_factory=dict)
    default_role: str = "qa_investigator"
    leeway_seconds: int = 30
    jwks_cache_seconds: int = 300
    timeout_seconds: float = 10.0


class OIDCVerifier:
    """Discovery + JWKS + RS256 verification with explicit rotation handling."""

    ALLOWED_ALGORITHMS = ("RS256",)

    def __init__(self, config: OIDCConfig, transport: Optional[httpx.BaseTransport] = None):
        self.config = config
        self._transport = transport
        self._discovery: Optional[Dict[str, Any]] = None
        self._jwks: Dict[str, Dict[str, Any]] = {}
        self._jwks_at: float = 0.0
        self._jwks_fetches = 0

    # -- HTTP -----------------------------------------------------------
    def _client(self) -> httpx.Client:
        return httpx.Client(timeout=self.config.timeout_seconds, transport=self._transport)

    # -- Discovery ------------------------------------------------------
    def discovery(self) -> Dict[str, Any]:
        if self._discovery is None:
            issuer = self.config.issuer.rstrip("/")
            try:
                with self._client() as client:
                    response = client.get(issuer + "/.well-known/openid-configuration")
                    response.raise_for_status()
                    data = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                raise OIDCError(f"discovery failed: {type(exc).__name__}") from exc
            if str(data.get("issuer", "")).rstrip("/") != issuer:
                raise OIDCError("discovery issuer does not match configured issuer")
            if not data.get("jwks_uri"):
                raise OIDCError("discovery document has no jwks_uri")
            self._discovery = data
        return self._discovery

    # -- JWKS -----------------------------------------------------------
    def _fetch_jwks(self) -> None:
        jwks_uri = self.discovery()["jwks_uri"]
        try:
            with self._client() as client:
                response = client.get(jwks_uri)
                response.raise_for_status()
                data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise OIDCError(f"JWKS fetch failed: {type(exc).__name__}") from exc
        self._jwks = {k["kid"]: k for k in data.get("keys", []) if k.get("kid")}
        self._jwks_at = time.time()
        self._jwks_fetches += 1

    def _key_for(self, kid: str) -> Dict[str, Any]:
        stale = time.time() - self._jwks_at > self.config.jwks_cache_seconds
        if not self._jwks or stale:
            self._fetch_jwks()
        if kid not in self._jwks:
            # Key rotation: refresh once before rejecting.
            self._fetch_jwks()
        if kid not in self._jwks:
            raise OIDCError("unknown signing key (kid)")
        return self._jwks[kid]

    # -- Verification ---------------------------------------------------
    def verify(self, token: str, nonce: Optional[str] = None) -> Dict[str, Any]:
        try:
            import jwt
            from jwt import PyJWK
        except ImportError as exc:  # pragma: no cover - optional extra
            raise OIDCError("OIDC extra not installed (pip install .[oidc])") from exc
        if not token:
            raise OIDCError("missing token")
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise OIDCError("malformed token") from exc
        if header.get("alg") not in self.ALLOWED_ALGORITHMS:
            raise OIDCError("signing algorithm not allowed")
        kid = header.get("kid")
        if not kid:
            raise OIDCError("token has no key id")
        jwk = self._key_for(str(kid))
        try:
            key = PyJWK(jwk).key
        except Exception as exc:
            raise OIDCError("invalid JWK") from exc
        options = {
            "require": ["exp", "iat", "iss", "sub"],
            "verify_aud": self.config.audience is not None,
        }
        try:
            claims = jwt.decode(
                token, key, algorithms=list(self.ALLOWED_ALGORITHMS),
                audience=self.config.audience, issuer=self.config.issuer,
                leeway=self.config.leeway_seconds, options=options,
            )
        except jwt.PyJWTError as exc:
            raise OIDCError(f"token rejected: {type(exc).__name__}") from exc
        if not str(claims.get("sub") or "").strip():
            raise OIDCError("missing subject")
        if nonce is not None and claims.get("nonce") != nonce:
            raise OIDCError("nonce mismatch")
        return claims

    def role_for(self, claims: Dict[str, Any]) -> str:
        raw = claims.get(self.config.role_claim)
        if isinstance(raw, (list, tuple)):
            values: List[str] = [str(x) for x in raw]
        else:
            values = [str(raw)] if raw else []
        for value in values:
            if value in self.config.role_map:
                return self.config.role_map[value]
        return self.config.default_role
