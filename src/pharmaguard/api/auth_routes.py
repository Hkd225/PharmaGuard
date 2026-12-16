"""Pilot authentication: local account login issuing HS256 bearer tokens.

Roles come from the server-side user record, never from the request body or
client headers. Passwords are verified against scrypt hashes.
"""
from __future__ import annotations

import time
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..domain.settings import get_settings
from ..storage.sqlite import get_local_user, session_scope
from .actor import ActorContext, get_current_actor
from .auth import issue_token, verify_or_dummy

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=500)


@router.post("/login")
def login(request: LoginRequest) -> Dict[str, Any]:
    """Authenticate a local account and return a short-lived bearer token."""
    settings = get_settings()
    if not settings.auth_secret:
        raise HTTPException(
            status_code=503,
            detail="Authentication is not configured (PHARMAGUARD_AUTH_SECRET missing)",
        )
    with session_scope() as session:
        user = get_local_user(session, request.username)
        stored = user.password_hash if user is not None else None
        password_ok = verify_or_dummy(stored, request.password)
        if user is None or user.disabled or not password_ok:
            # Same message for unknown/disabled/wrong password (no enumeration).
            raise HTTPException(status_code=401, detail="Username atau password salah")
        expires_in = settings.auth_token_ttl_seconds
        token = issue_token(
            {
                "sub": user.username,
                "role": user.role,
                "exp": time.time() + expires_in,
            },
            settings.auth_secret,
            settings.auth_issuer,
            ttl_seconds=expires_in,
        )
        return {
            "access_token": token,
            "token_type": "bearer",
            "role": user.role,
            "expires_in": expires_in,
        }


@router.get("/me")
def me(actor: ActorContext = Depends(get_current_actor)) -> Dict[str, Any]:
    """Identity as resolved by the backend (not by the client)."""
    return {"actor_id": actor.actor_id, "role": actor.role.value, "source": actor.source}
