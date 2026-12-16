"""OIDC actor resolution (optional; requires the `oidc` extra).

Identity and role come from the verified token, never from client headers.
"""
from __future__ import annotations

import json
from typing import Any, Dict, Optional

from fastapi import HTTPException, Request

from ..domain.enums import RoleName
from ..domain.settings import get_settings
from ..providers.oidc import OIDCConfig, OIDCError, OIDCVerifier

_verifier: Optional[OIDCVerifier] = None


def reset_oidc_verifier() -> None:
    """Clear the cached verifier (tests / runtime reconfiguration)."""
    global _verifier
    _verifier = None


def get_oidc_verifier() -> OIDCVerifier:
    global _verifier
    if _verifier is None:
        settings = get_settings()
        if not settings.oidc_issuer:
            raise HTTPException(
                status_code=503,
                detail="OIDC is not configured (PHARMAGUARD_OIDC_ISSUER missing)",
            )
        try:
            role_map = json.loads(settings.oidc_role_map or "{}")
        except ValueError as exc:
            raise HTTPException(status_code=503, detail="OIDC role map is not valid JSON") from exc
        _verifier = OIDCVerifier(OIDCConfig(
            issuer=settings.oidc_issuer,
            audience=settings.oidc_audience,
            role_claim=settings.oidc_role_claim,
            role_map={str(k): str(v) for k, v in role_map.items()},
            default_role=settings.oidc_default_role,
            jwks_cache_seconds=settings.oidc_jwks_cache_seconds,
        ))
    return _verifier


def resolve_oidc_actor(request: Request) -> Dict[str, Any]:
    auth = (request.headers.get("Authorization") or "").strip()
    if not auth.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    verifier = get_oidc_verifier()
    try:
        claims = verifier.verify(auth[7:].strip())
    except OIDCError as exc:
        raise HTTPException(status_code=401, detail=f"invalid OIDC token: {exc}") from exc
    role_name = verifier.role_for(claims)
    try:
        role = RoleName(role_name)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="OIDC role mapping produced an unknown role") from exc
    return {"actor_id": str(claims.get("sub")), "role": role}
