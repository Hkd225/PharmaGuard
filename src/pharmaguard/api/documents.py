"""Document API — master §7/§10.

Upload → classify → store DRAFT (master §8: never authoritative by default).
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile

from pharmaguard.domain.enums import ActorType, DocumentStatus
from pharmaguard.domain.ids import new_id
from pharmaguard.domain.models import AuditEvent, Document, DocumentVersion
from pharmaguard.domain.settings import get_settings
from pharmaguard.governance import (
    APPROVE_DOCUMENT_VERSION,
    READ,
    UPLOAD_DOCUMENT,
    PolicyEngine,
)
from pharmaguard.ingestion import ingest_file, IngestionError
from pharmaguard.storage.sqlite import (
    append_audit_event,
    get_document,
    list_documents,
    save_document,
    save_document_chunks,
    session_scope,
    set_document_version_status,
)

from .actor import ActorContext, get_current_actor
from .schemas import DocumentSummary

router = APIRouter(prefix="/documents", tags=["documents"])
POLICY = PolicyEngine()


def _sanitize_filename(filename: str) -> str:
    """Path-traversal guard (master §9.3)."""
    base = os.path.basename(filename or "upload").replace("\\", "/").split("/")[-1]
    if not base or base in {".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid filename")
    return base


@router.post("", response_model=Document)
async def upload_document(
    file: UploadFile,
    actor: ActorContext = Depends(get_current_actor),
):
    """Upload + ingest (master §A). Stored as DRAFT (master §8)."""
    POLICY.require(actor.role, UPLOAD_DOCUMENT)
    settings = get_settings()
    filename = _sanitize_filename(file.filename or "upload")
    ext = Path(filename).suffix.lower()
    if ext not in {t.lower() for t in settings.allowed_upload_types}:
        raise HTTPException(status_code=415, detail=f"File type '{ext}' not allowed")
    content = await file.read()
    if len(content) > settings.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds size limit")

    settings.documents_dir.mkdir(parents=True, exist_ok=True)
    # Unique name (master §8: prevent accidental overwrites).
    target = settings.documents_dir / filename
    while target.exists():
        target = settings.documents_dir / f"{uuid.uuid4().hex[:8]}_{filename}"
    target.write_bytes(content)

    try:
        result = ingest_file(target, settings)
    except IngestionError as exc:
        # Master §A: malformed files fail safely — clean the staged copy.
        target.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc))
    with session_scope() as session:
        doc = save_document(session, result.document)
        save_document_chunks(session, result.chunks)
        append_audit_event(
            session,
            AuditEvent(
                event_id=new_id("EVT"),
                actor_id=actor.actor_id,
                actor_type=ActorType.HUMAN,
                action="document_uploaded",
                entity_type="document",
                entity_id=doc.document_id,
                event_type="created",
                details={
                    "filename": filename,
                    "doc_type": result.classification.type.value,
                    "classification_confidence": result.classification.confidence,
                    "warnings": result.warnings,
                },
            ),
        )
        return doc


@router.get("", response_model=List[DocumentSummary])
def list_documents_endpoint(
    limit: int = Query(200, ge=1, le=500),
    actor: ActorContext = Depends(get_current_actor),
):
    POLICY.require(actor.role, READ)
    with session_scope() as session:
        return [
            DocumentSummary(
                document_id=d.document_id,
                name=d.name,
                title=d.title,
                doc_type=d.doc_type.value,
                status=d.status.value,
                owner_role=d.owner_role,
                version_count=len(d.versions),
                approved_version=(d.approved_version.version if d.approved_version else None),
                created_at=d.created_at,
            )
            for d in list_documents(session, limit=limit)
        ]


@router.get("/{document_id}", response_model=Document)
def get_document_endpoint(document_id: str, actor: ActorContext = Depends(get_current_actor)):
    POLICY.require(actor.role, READ)
    with session_scope() as session:
        doc = get_document(session, document_id)
        if doc is None:
            raise HTTPException(status_code=404, detail=f"Document {document_id} not found")
        return doc


@router.post("/{document_id}/approve", response_model=Document)
def approve_document_version_endpoint(document_id: str, actor: ActorContext = Depends(get_current_actor)):
    """Human approval of a document version — never the uploader (master §8)."""
    POLICY.require(actor.role, APPROVE_DOCUMENT_VERSION)
    with session_scope() as session:
        doc = get_document(session, document_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Document not found")
        version = doc.current_version or doc.approved_version
        if version is None:
            raise HTTPException(status_code=409, detail="Document has no version to approve")
        try:
            set_document_version_status(
                session, document_id, version.version, DocumentStatus.APPROVED, actor.actor_id
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        append_audit_event(
            session,
            AuditEvent(
                event_id=new_id("EVT"),
                actor_id=actor.actor_id,
                actor_type=ActorType.HUMAN,
                action="document_version_approved",
                entity_type="document",
                entity_id=document_id,
                event_type="updated",
                details={"version": version.version},
            ),
        )
        return get_document(session, document_id)
