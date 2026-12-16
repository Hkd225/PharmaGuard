"""Evidence explorer — master §7/§10.

Full citation validation (master §6, §E) is the Evidence Verification Engine
(Phase 6); Phase 7 lists stored evidence + deterministic existence checks.
"""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query

from pharmaguard.domain.models import Evidence
from pharmaguard.governance import PolicyEngine, READ
from pharmaguard.storage.sqlite import evidence_exists, list_evidence, session_scope

from .actor import ActorContext, get_current_actor

router = APIRouter(prefix="/evidence", tags=["evidence"])
POLICY = PolicyEngine()


@router.get("", response_model=List[Evidence])
def list_evidence_endpoint(
    investigation_id: str = Query(..., description="Investigation to list evidence for"),
    limit: int = Query(500, ge=1, le=2000),
    actor: ActorContext = Depends(get_current_actor),
):
    POLICY.require(actor.role, READ)
    with session_scope() as session:
        return list_evidence(session, investigation_id, limit=limit)


@router.get("/exists")
def evidence_exists_endpoint(
    evidence_id: str = Query(...),
    investigation_id: str = Query(..., description="Scope: only this investigation's evidence"),
    actor: ActorContext = Depends(get_current_actor),
):
    """Deterministic, investigation-scoped existence check (master §E).

    D2: existence is scoped to the investigation. A global lookup would leak
    and accept evidence owned by another investigation.
    """
    POLICY.require(actor.role, READ)
    with session_scope() as session:
        from pharmaguard.storage.sqlite import get_evidence

        stored = get_evidence(session, evidence_id)
        scoped = stored is not None and stored.investigation_id == investigation_id
        return {"evidence_id": evidence_id, "investigation_id": investigation_id,
                "exists": scoped}
