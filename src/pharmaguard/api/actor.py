"""API actor resolution — master §9.1/§10 + server-side authentication.

Two modes (settings.auth_mode):
  `legacy` (default, prototype/tests): X-Actor-Id + X-Actor-Role headers.
  `token`  (hardened): validated Bearer token; X-Actor-* are IGNORED; role is
           read from trusted server-side token claims, never from the client.
"""
from __future__ import annotations

from fastapi import HTTPException, Request
from pydantic import BaseModel

from pharmaguard.domain.enums import RoleName
from pharmaguard.domain.settings import get_settings

from .auth import actor_from_token


class ActorContext(BaseModel):
    actor_id: str
    role: RoleName
    source: str = "header"


def get_current_actor(request: Request) -> ActorContext:
    settings = get_settings()
    mode = (settings.auth_mode or "legacy").lower()
    if mode == "token":
        ident = actor_from_token(request, settings.auth_secret or "", settings.auth_issuer)
        actor_id = (ident["actor_id"] or "").strip() or "unknown"
        return ActorContext(actor_id=actor_id, role=ident["role"], source="token")
    if mode == "oidc":
        from .oidc_auth import resolve_oidc_actor
        from .oidc_flow import session_from_cookie

        if (request.headers.get("Authorization") or "").lower().startswith("bearer "):
            ident = resolve_oidc_actor(request)
            return ActorContext(actor_id=ident["actor_id"], role=ident["role"], source="oidc")
        session_ident = session_from_cookie(request)
        if session_ident is not None:
            return ActorContext(
                actor_id=str(session_ident["actor_id"]), role=session_ident["role"], source="session"
            )
        raise HTTPException(status_code=401, detail="missing OIDC token or session")
    # legacy prototype mode
    actor_id = (request.headers.get("X-Actor-Id") or "").strip()
    role_raw = (request.headers.get("X-Actor-Role") or "").strip()
    try:
        role = RoleName(role_raw) if role_raw else RoleName.QA_INVESTIGATOR
    except ValueError:
        raise HTTPException(status_code=422, detail="invalid role header")
    if not actor_id:
        actor_id = settings.admin_usernames[0]
    return ActorContext(actor_id=actor_id, role=role, source="header")
