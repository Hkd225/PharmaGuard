"""SQLite storage layer — master §8.

Phase 1 core tables: `investigations`, `human_reviews`, `audit_events`.
Phase 2: `documents`, `document_versions`.
Phase 3: `document_chunks` (chunk provenance, master §B).
Later phases add `evidence`, `timeline_events`, `historical_incidents`,
`root_cause_hypotheses`, `capa_recommendations`, `verification_results`,
`kg_nodes`, `kg_edges` (all appended in their phases).

Audit events are append-only by convention: the application only inserts
(master §9.4). A tamper-evident hash chain is reserved (§9.4) — see
docs/limitations.md for why it is not enforced.

All functions accept/return domain models (master §6) — no ORM objects leak
into other layers.
"""

from __future__ import annotations

import json
import logging
import time
from contextlib import contextmanager
from typing import Dict, Iterator, List, Optional

from sqlalchemy import Column, Boolean, Float, ForeignKey, Integer, PrimaryKeyConstraint, String, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from ..domain.enums import ActorType, ApprovalAction, DocumentStatus, DocumentType, InvestigationStatus, RoleName

from ..domain.models import (
    AuditEvent,
    CAPARecommendation,
    Document,
    DocumentChunk,
    DocumentVersion,
    Evidence,
    HumanReview,
    Investigation,
    InvestigationReport,
    RootCauseHypothesis,
    SOPReference,
    TimelineEvent,
    HistoricalIncident,
)
from ..domain.settings import get_settings


class Base(DeclarativeBase):
    """Common base for all ORM tables."""


def _or(value) -> str:
    return json.dumps(value, default=str, sort_keys=True)


class ORMInvestigation(Base):
    __tablename__ = "investigations"

    investigation_id = Column(String, primary_key=True)
    title = Column(String, nullable=False)
    description = Column(String, nullable=False)
    priority = Column(Integer, nullable=False, default=3)
    status = Column(String, nullable=False, index=True, default="created")
    deviation_id = Column(String, nullable=True)
    document_ids = Column(String, default="[]", nullable=False)
    equipment_ids = Column(String, default="[]", nullable=False)
    batch_ids = Column(String, default="[]", nullable=False)
    active_agents = Column(String, default="[]", nullable=False)
    agent_outputs = Column(String, default="[]", nullable=False)
    timeline_event_ids = Column(String, default="[]", nullable=False)
    hypothesis_ids = Column(String, default="[]", nullable=False)
    capa_ids = Column(String, default="[]", nullable=False)
    verification_ids = Column(String, default="[]", nullable=False)
    report_id = Column(String, nullable=True)
    review_requested_at = Column(Integer, nullable=True)
    review_action = Column(String, nullable=True)
    reviewed_by = Column(String, nullable=True)
    rejected_by = Column(String, nullable=True)
    closed_by = Column(String, nullable=True)
    owner_actor_id = Column(String, nullable=True)
    created_at = Column(Integer, nullable=False)
    updated_at = Column(Integer, nullable=False)


class ORMHumanReview(Base):
    __tablename__ = "human_reviews"

    review_id = Column(String, primary_key=True)
    investigation_id = Column(String, index=True, nullable=False)
    actor_id = Column(String, nullable=False)
    actor_type = Column(String, nullable=False)
    role = Column(String, nullable=False)
    action = Column(String, nullable=False)
    notes = Column(String, default="", nullable=False)
    timestamp = Column(Integer, nullable=False)


class ORMAuditEvent(Base):
    """Append-only by convention (master §9.4)."""

    __tablename__ = "audit_events"

    event_id = Column(String, primary_key=True)
    timestamp = Column(Integer, nullable=False)
    actor_id = Column(String, nullable=False)
    actor_type = Column(String, nullable=False)
    action = Column(String, nullable=False)
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=False)
    event_type = Column(String, default="audited", nullable=False)
    previous_state = Column(String, nullable=True)
    new_state = Column(String, nullable=True)
    details = Column(String, default="{}", nullable=False)
    output_hash = Column(String, nullable=True)
    chain_id = Column(String, nullable=True)
    actor_role = Column(String, nullable=True)
    previous_hash = Column(String, nullable=True)
    event_hash = Column(String, nullable=True)


class ORMDocument(Base):
    """Master §6 `Document` — reference records (DRAFT by default, §8)."""

    __tablename__ = "documents"

    document_id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    title = Column(String, nullable=False)
    doc_type = Column(String, nullable=False)
    owner_role = Column(String, nullable=False)
    tags = Column(String, default="[]", nullable=False)
    status = Column(String, default="draft", index=True, nullable=False)
    created_at = Column(Integer, nullable=False)
    updated_at = Column(Integer, nullable=False)


class ORMDocumentVersion(Base):
    """Master §6 `DocumentVersion` — immutable by convention (§8)."""

    __tablename__ = "document_versions"

    document_id = Column(String, ForeignKey("documents.document_id"), nullable=False)
    version = Column(String, nullable=False)
    status = Column(String, default="draft", nullable=False)
    title = Column(String, nullable=False)
    doc_type = Column(String, nullable=False)
    source_path = Column(String, nullable=False)
    storage_path = Column(String, nullable=False)
    sha256 = Column(String, nullable=False)
    byte_size = Column(Integer, nullable=False)
    page_count = Column(Integer, nullable=True)
    section_count = Column(Integer, nullable=True)
    extracted_text_path = Column(String, nullable=True)
    effective_start = Column(String, nullable=True)
    effective_end = Column(String, nullable=True)
    approved_by = Column(String, nullable=True)
    approved_at = Column(Integer, nullable=True)
    rejected_by = Column(String, nullable=True)
    rejected_at = Column(Integer, nullable=True)
    created_at = Column(Integer, nullable=False)
    modified_at = Column(Integer, nullable=False)

    __table_args__ = (PrimaryKeyConstraint("document_id", "version"),)


class ORMDocumentChunk(Base):
    """Master §6 `DocumentChunk` — retrieval-ready chunks with provenance."""

    __tablename__ = "document_chunks"

    chunk_id = Column(String, primary_key=True)
    document_id = Column(String, index=True, nullable=False)
    document_version = Column(String, index=True, nullable=False)
    section = Column(String, nullable=True)
    page_number = Column(Integer, nullable=True)
    chunk_index = Column(Integer, nullable=False)
    text = Column(String, nullable=False)
    start_offset = Column(Integer, nullable=True)
    end_offset = Column(Integer, nullable=True)
    text_hash = Column(String, nullable=False)
    vector_id = Column(String, nullable=True)
    created_at = Column(Integer, nullable=False)


class ORMHistoricalIncident(Base):
    """Master §C `HistoricalIncident` — similarity recorded, causation NOT asserted (§3.2)."""

    __tablename__ = "historical_incidents"

    incident_id = Column(String, primary_key=True)
    investigation_id = Column(String, index=True, nullable=False)
    title = Column(String, nullable=False)
    summary = Column(String, nullable=False)
    root_cause = Column(String, nullable=True)
    date = Column(Integer, nullable=True)
    equipment_ids = Column(String, default="[]", nullable=False)
    process_ids = Column(String, default="[]", nullable=False)
    batch_numbers = Column(String, default="[]", nullable=False)
    similarity_score = Column(Float, nullable=False)
    similarity_note = Column(String, nullable=True)


class ORMEvidence(Base):
    """Master §6 `Evidence` (Phase 7 — artifact storage for verification)."""

    __tablename__ = "evidence"

    evidence_id = Column(String, primary_key=True)
    investigation_id = Column(String, index=True, nullable=False)
    document_id = Column(String, index=True, nullable=False)
    document_version = Column(String, nullable=False)
    page_number = Column(Integer, nullable=True)
    section = Column(String, nullable=True)
    exact_quote = Column(String, nullable=False)
    source_hash = Column(String, nullable=False)
    timestamp = Column(Integer, nullable=True)
    extraction_method = Column(String, nullable=False)
    verification_status = Column(String, default="pending", nullable=False)
    confidence = Column(String, nullable=True)
    support = Column(String, nullable=True)
    cited_by = Column(String, default="[]", nullable=False)
    ingested_by = Column(String, default="document_analysis", nullable=False)
    created_at = Column(Integer, nullable=False)


class ORMTimelineEvent(Base):
    """Master §6 `TimelineEvent` (Phase 7)."""

    __tablename__ = "timeline_events"

    event_id = Column(String, primary_key=True)
    investigation_id = Column(String, index=True, nullable=False)
    event_type = Column(String, nullable=False)
    description = Column(String, nullable=False)
    event_time = Column(Integer, nullable=True)
    timezone = Column(String, nullable=True)
    source_ref = Column(String, nullable=True)
    evidence_ids = Column(String, default="[]", nullable=False)
    is_conflicting = Column(Boolean, default=False, nullable=False)
    # D4 — structured observation fields (master §F2/§D4 — remediation).
    entity = Column(String, nullable=True)
    parameter = Column(String, nullable=True)
    value = Column(Float, nullable=True)
    unit = Column(String, nullable=True)
    source_agent_id = Column(String, default="timeline_agent", nullable=False)
    created_at = Column(Integer, nullable=False)


class ORMRootCauseHypothesis(Base):
    """Master §6 `RootCauseHypothesis` (Phase 7)."""

    __tablename__ = "root_cause_hypotheses"

    hypothesis_id = Column(String, primary_key=True)
    investigation_id = Column(String, index=True, nullable=False)
    rank = Column(Integer, nullable=False)
    description = Column(String, nullable=False)
    method = Column(String, nullable=False)
    status = Column(String, default="candidate", nullable=False)
    supporting_evidence_ids = Column(String, default="[]", nullable=False)
    contradicting_evidence_ids = Column(String, default="[]", nullable=False)
    assumptions = Column(String, default="[]", nullable=False)
    confidence_assessment = Column(String, nullable=False)
    missing_information = Column(String, default="[]", nullable=False)
    reasoning_summary = Column(String, default="", nullable=False)
    source_agent_id = Column(String, default="root_cause_agent", nullable=False)
    created_at = Column(Integer, nullable=False)


class ORMCAPARecommendation(Base):
    """Master §6/§F `CAPARecommendation` (Phase 7)."""

    __tablename__ = "capa_recommendations"

    capa_id = Column(String, primary_key=True)
    investigation_id = Column(String, index=True, nullable=True)
    hypothesis_id = Column(String, index=True, nullable=False)
    action_type = Column(String, nullable=False)
    description = Column(String, nullable=False)
    expected_outcome = Column(String, nullable=True)
    risk_considerations = Column(String, nullable=True)
    effectiveness_check = Column(String, nullable=True)
    verification_method = Column(String, nullable=True)
    responsible_role = Column(String, nullable=True)
    sop_references = Column(String, default="[]", nullable=False)
    supporting_evidence_ids = Column(String, default="[]", nullable=False)
    approval_status = Column(String, default="proposed", nullable=False)
    approved_by = Column(String, nullable=True)
    approved_at = Column(Integer, nullable=True)
    rejected_by = Column(String, nullable=True)
    rejected_at = Column(Integer, nullable=True)
    notes = Column(String, nullable=True)
    created_at = Column(Integer, nullable=False)


class ORMInvestigationReport(Base):
    """Master §6 `InvestigationReport` (Phase 7)."""

    __tablename__ = "investigation_reports"

    report_id = Column(String, primary_key=True)
    investigation_id = Column(String, index=True, nullable=False)
    status = Column(String, default="draft", nullable=False)
    generated_at = Column(Integer, nullable=False)
    generated_by = Column(String, nullable=False)
    version = Column(Integer, default=1, nullable=False)
    content = Column(String, default="", nullable=False)
    content_hash = Column(String, default="", nullable=False)
    approved_by = Column(String, nullable=True)
    approved_at = Column(Integer, nullable=True)
    superseded_by = Column(String, nullable=True)


# ---------------------------------------------------------------------------
# Engine / session plumbing
# ---------------------------------------------------------------------------

def make_engine():
    """Create the engine from settings (master §8). Idempotent init."""
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    eng = create_engine(
        settings.db_url,
        connect_args={"check_same_thread": False},
    )
    # SQLite disables foreign keys per connection by default; enable on EVERY
    # connection (pooling and reconnection events included).
    from sqlalchemy import event

    @event.listens_for(eng, "connect")
    def _enable_foreign_keys(dbapi_conn, _record):  # pragma: no cover - callback
        try:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
        except Exception:
            logger.warning("Could not enable PRAGMA foreign_keys on new connection", exc_info=True)

    return eng


engine = make_engine()
session_local = sessionmaker(autoflush=False, expire_on_commit=False, bind=engine)


def init_db() -> None:
    """Create all tables. Idempotent — safe to call repeatedly.

    Also applies non-destructive column migrations for the D4/F2 extensions
    (`ALTER TABLE ADD COLUMN` — existing rows are preserved).
    """
    # Register Knowledge Graph ORM models before create_all so kg_nodes /
    # kg_edges are created on fresh startup, not only when imported elsewhere.
    try:
        import pharmaguard.knowledge_graph.storage  # noqa: F401
    except Exception:
        logger.warning("Knowledge Graph storage models could not be registered", exc_info=True)
    Base.metadata.create_all(bind=engine)
    _ensure_timeline_columns()
    _ensure_audit_hash_columns()
    _ensure_investigation_owner_column()




def _ensure_audit_hash_columns() -> None:
    """Add tamper-evident audit columns to existing audit_events (non-destructive)."""
    from sqlalchemy import text
    with engine.connect() as conn:
        try:
            existing = {row[1] for row in conn.execute(text("PRAGMA table_info(audit_events)")).fetchall()}
        except Exception:
            logger.debug("audit_events table not available for hash-column migration", exc_info=True)
            return
        for col in ("actor_role", "previous_hash", "event_hash"):
            if col not in existing:
                try:
                    conn.execute(text(f"ALTER TABLE audit_events ADD COLUMN {col} VARCHAR"))
                    conn.commit()
                except Exception:
                    logger.exception("Failed to add audit column %s", col)
                    raise



def _ensure_investigation_owner_column() -> None:
    """Add owner_actor_id to existing investigations (non-destructive)."""
    from sqlalchemy import text
    with engine.connect() as conn:
        try:
            cols = {row[1] for row in conn.execute(text("PRAGMA table_info(investigations)")).fetchall()}
        except Exception:
            logger.debug("investigations table not available for owner migration", exc_info=True)
            return
        if "owner_actor_id" not in cols:
            conn.execute(text("ALTER TABLE investigations ADD COLUMN owner_actor_id VARCHAR"))
            conn.commit()

def _ensure_timeline_columns() -> None:
    """Add D4/F2 timeline columns to existing `timeline_events` tables.

    Non-destructive: only adds columns that are missing (master §F8-style
    migration safety; never recreates or drops data).
    """
    from sqlalchemy import text

    new_cols = {
        "entity": "VARCHAR",
        "parameter": "VARCHAR",
        "value": "FLOAT",
        "unit": "VARCHAR",
    }
    try:
        with engine.connect() as conn:
            rows = conn.execute(text("PRAGMA table_info(timeline_events)")).fetchall()
            existing = {r[1] for r in rows}
            for col, ddl_type in new_cols.items():
                if col not in existing:
                    try:
                        conn.execute(
                            text(f"ALTER TABLE timeline_events ADD COLUMN {col} {ddl_type}")
                        )
                        conn.commit()
                    except Exception:
                        logging.getLogger("pharmaguard").exception(
                            "Migration D4 failed: ALTER TABLE timeline_events "
                            "ADD COLUMN %s (%s)", col, ddl_type
                        )
                        raise
                    # Verify the column actually landed on the database (master §D4).
                    check = conn.execute(text("PRAGMA table_info(timeline_events)")).fetchall()
                    if col not in {r[1] for r in check}:
                        raise RuntimeError(
                            f"Migration D4 verification failed: column {col} not present "
                            f"after ALTER TABLE on {engine.url}"
                        )
    except Exception:
        logging.getLogger("pharmaguard").exception(
            "Migration D4 aborted: timeline_events schema migration failed "
            "(database not modified beyond ALTERs already committed)"
        )
        raise


@contextmanager
def session_scope() -> Iterator[Session]:
    session = session_local()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Domain ↔ ORM converters
# ---------------------------------------------------------------------------

def _investigation_to_orm(inv: Investigation) -> ORMInvestigation:
    review_action = inv.review_action
    return ORMInvestigation(
        investigation_id=inv.investigation_id,
        title=inv.title,
        description=inv.description,
        priority=inv.priority,
        status=inv.status.value,
        deviation_id=inv.deviation_id,
        document_ids=_or(inv.document_ids),
        equipment_ids=_or(inv.equipment_ids),
        batch_ids=_or(inv.batch_ids),
        active_agents=_or(inv.active_agents),
        agent_outputs=_or([o.model_dump(mode="json") for o in inv.agent_outputs]),
        timeline_event_ids=_or(inv.timeline_event_ids),
        hypothesis_ids=_or(inv.hypothesis_ids),
        capa_ids=_or(inv.capa_ids),
        verification_ids=_or(inv.verification_ids),
        report_id=inv.report_id,
        review_requested_at=inv.review_requested_at,
        review_action=review_action.value if review_action else None,
        reviewed_by=inv.reviewed_by,
        rejected_by=inv.rejected_by,
        closed_by=inv.closed_by,
        owner_actor_id=inv.owner_actor_id,
        created_at=inv.created_at,
        updated_at=inv.updated_at,
    )


def _investigation_from_orm(row: ORMInvestigation) -> Investigation:
    from ..domain.contracts import AgentOutput

    return Investigation(
        investigation_id=row.investigation_id,
        title=row.title,
        description=row.description,
        priority=row.priority,
        status=InvestigationStatus(row.status),
        deviation_id=row.deviation_id,
        document_ids=json.loads(row.document_ids),
        equipment_ids=json.loads(row.equipment_ids),
        batch_ids=json.loads(row.batch_ids),
        active_agents=json.loads(row.active_agents),
        agent_outputs=[
            AgentOutput(**data) for data in json.loads(row.agent_outputs)
        ],
        timeline_event_ids=json.loads(row.timeline_event_ids),
        hypothesis_ids=json.loads(row.hypothesis_ids),
        capa_ids=json.loads(row.capa_ids),
        verification_ids=json.loads(row.verification_ids),
        report_id=row.report_id,
        review_requested_at=row.review_requested_at,
        review_action=ApprovalAction(row.review_action) if row.review_action else None,
        reviewed_by=row.reviewed_by,
        rejected_by=row.rejected_by,
        closed_by=row.closed_by,
        owner_actor_id=getattr(row, "owner_actor_id", None),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _human_review_to_orm(review: HumanReview) -> ORMHumanReview:
    return ORMHumanReview(
        review_id=review.review_id,
        investigation_id=review.investigation_id,
        actor_id=review.actor_id,
        actor_type=review.actor_type.value,
        role=review.role.value,
        action=review.action.value,
        notes=review.notes,
        timestamp=review.timestamp,
    )


def _human_review_from_orm(row: ORMHumanReview) -> HumanReview:
    return HumanReview(
        review_id=row.review_id,
        investigation_id=row.investigation_id,
        actor_id=row.actor_id,
        actor_type=ActorType(row.actor_type),
        role=RoleName(row.role),
        action=ApprovalAction(row.action),
        notes=row.notes,
        timestamp=row.timestamp,
    )


def _audit_event_to_orm(event: AuditEvent) -> ORMAuditEvent:
    return ORMAuditEvent(
        event_id=event.event_id,
        timestamp=event.timestamp,
        actor_id=event.actor_id,
        actor_type=event.actor_type.value,
        action=event.action,
        entity_type=event.entity_type,
        entity_id=event.entity_id,
        event_type=event.event_type,
        previous_state=event.previous_state,
        new_state=event.new_state,
        details=_or(event.details),
        output_hash=event.output_hash,
        chain_id=event.chain_id,
        actor_role=event.actor_role,
        previous_hash=event.previous_hash,
        event_hash=event.event_hash,
    )


def _audit_event_from_orm(row: ORMAuditEvent) -> AuditEvent:
    return AuditEvent(
        event_id=row.event_id,
        timestamp=row.timestamp,
        actor_id=row.actor_id,
        actor_type=ActorType(row.actor_type),
        action=row.action,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        event_type=row.event_type,
        previous_state=row.previous_state,
        new_state=row.new_state,
        details=json.loads(row.details),
        output_hash=row.output_hash,
        chain_id=row.chain_id,
        actor_role=getattr(row, "actor_role", None),
        previous_hash=getattr(row, "previous_hash", None),
        event_hash=getattr(row, "event_hash", None),
    )


# ---------------------------------------------------------------------------
# CRUD — Investigation / HumanReview / AuditEvent
# ---------------------------------------------------------------------------

def save_investigation(session: Session, investigation: Investigation) -> Investigation:
    """Insert or replace an investigation. Cross-field validation happens in
    governance/orchestration (master §5/§6); storage is dumb persistence."""
    orm = _investigation_to_orm(investigation)
    if session.get(ORMInvestigation, investigation.investigation_id) is None:
        session.add(orm)
    else:
        session.merge(orm)
    session.flush()
    return investigation


def get_investigation(session: Session, investigation_id: str) -> Optional[Investigation]:
    row = session.get(ORMInvestigation, investigation_id)
    return _investigation_from_orm(row) if row else None


def list_investigations(
    session: Session,
    status: Optional[str] = None,
    limit: int = 100,
) -> List[Investigation]:
    q = session.query(ORMInvestigation).order_by(ORMInvestigation.updated_at.desc())
    if status:
        q = q.filter(ORMInvestigation.status == status)
    return [_investigation_from_orm(r) for r in q.limit(limit).all()]


def list_pending_reviews(session: Session) -> List[Investigation]:
    """Investigations awaiting human review (master §5 HUMAN_REVIEW state)."""
    rows = (
        session.query(ORMInvestigation)
        .filter(ORMInvestigation.status == InvestigationStatus.HUMAN_REVIEW.value)
        .order_by(ORMInvestigation.review_requested_at.desc())
        .all()
    )
    return [_investigation_from_orm(r) for r in rows]


def save_human_review(session: Session, review: HumanReview) -> HumanReview:
    session.add(_human_review_to_orm(review))
    session.flush()
    return review


def list_human_reviews(
    session: Session, investigation_id: Optional[str] = None
) -> List[HumanReview]:
    q = session.query(ORMHumanReview)
    if investigation_id:
        q = q.filter(ORMHumanReview.investigation_id == investigation_id)
    return [_human_review_from_orm(r) for r in q.order_by(ORMHumanReview.timestamp).all()]



_GENESIS_HASH = "0" * 64


def _compute_event_hash(payload, previous_hash):
    import hashlib as _hashlib
    canon = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)
    return _hashlib.sha256((canon + "|" + (previous_hash or _GENESIS_HASH)).encode("utf-8")).hexdigest()


def append_audit_event(session: Session, event: AuditEvent) -> AuditEvent:
    """Append-only + tamper-evident hash chain (single transaction)."""
    session.flush()
    prev = (
        session.query(ORMAuditEvent)
        .order_by(text("rowid DESC"))
        .first()
    )
    previous_hash = prev.event_hash if prev and prev.event_hash else _GENESIS_HASH
    payload = {
        "event_id": event.event_id,
        "timestamp": event.timestamp,
        "actor_id": event.actor_id,
        "actor_type": event.actor_type.value,
        "actor_role": event.actor_role,
        "action": event.action,
        "entity_type": event.entity_type,
        "entity_id": event.entity_id,
        "event_type": event.event_type,
        "previous_state": event.previous_state,
        "new_state": event.new_state,
        "details": event.details,
        "output_hash": event.output_hash,
    }
    event.previous_hash = previous_hash
    event.event_hash = _compute_event_hash(payload, previous_hash)
    orm = _audit_event_to_orm(event)
    session.add(orm)
    session.flush()
    return event


def list_audit_events(
    session: Session,
    entity_id: Optional[str] = None,
    limit: int = 500,
) -> List[AuditEvent]:
    q = session.query(ORMAuditEvent).order_by(text("rowid ASC"))
    if entity_id:
        q = q.filter(ORMAuditEvent.entity_id == entity_id)
    return [_audit_event_from_orm(r) for r in q.limit(limit).all()]


# ---------------------------------------------------------------------------
# CRUD — Document / DocumentVersion (master §6, §8, §A)
# ---------------------------------------------------------------------------

def _document_to_orm(doc: Document) -> ORMDocument:
    return ORMDocument(
        document_id=doc.document_id,
        name=doc.name,
        title=doc.title,
        doc_type=doc.doc_type.value,
        owner_role=doc.owner_role,
        tags=_or(doc.tags),
        status=doc.status.value,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


def _document_from_orm(
    row: ORMDocument, versions: Optional[List[DocumentVersion]] = None
) -> Document:
    return Document(
        document_id=row.document_id,
        name=row.name,
        title=row.title,
        doc_type=DocumentType(row.doc_type),
        owner_role=row.owner_role,
        tags=json.loads(row.tags),
        status=DocumentStatus(row.status),
        versions=versions or [],
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _document_version_to_orm(dv: DocumentVersion) -> ORMDocumentVersion:
    return ORMDocumentVersion(
        document_id=dv.document_id,
        version=dv.version,
        status=dv.status.value,
        title=dv.title,
        doc_type=dv.doc_type.value,
        source_path=dv.source_path,
        storage_path=dv.storage_path,
        sha256=dv.sha256,
        byte_size=dv.byte_size,
        page_count=dv.page_count,
        section_count=dv.section_count,
        extracted_text_path=dv.extracted_text_path,
        effective_start=dv.effective_start,
        effective_end=dv.effective_end,
        approved_by=dv.approved_by,
        approved_at=dv.approved_at,
        rejected_by=dv.rejected_by,
        rejected_at=dv.rejected_at,
        created_at=dv.created_at,
        modified_at=dv.modified_at,
    )


def _document_version_from_orm(row: ORMDocumentVersion) -> DocumentVersion:
    return DocumentVersion(
        document_id=row.document_id,
        version=row.version,
        status=DocumentStatus(row.status),
        title=row.title,
        doc_type=DocumentType(row.doc_type),
        source_path=row.source_path,
        storage_path=row.storage_path,
        sha256=row.sha256,
        byte_size=row.byte_size,
        page_count=row.page_count,
        section_count=row.section_count,
        extracted_text_path=row.extracted_text_path,
        effective_start=row.effective_start,
        effective_end=row.effective_end,
        approved_by=row.approved_by,
        approved_at=row.approved_at,
        rejected_by=row.rejected_by,
        rejected_at=row.rejected_at,
        created_at=row.created_at,
        modified_at=row.modified_at,
    )


def save_document(session: Session, document: Document) -> Document:
    """Save/replace a document and its versions (Phase 2).

    Replacing is by NEW uploads: versions are deleted and re-added per the
    `Document` aggregate; never mutate a stored version (master §8).
    """
    session.query(ORMDocumentVersion).filter(
        ORMDocumentVersion.document_id == document.document_id
    ).delete()
    orm = _document_to_orm(document)
    if session.get(ORMDocument, document.document_id) is None:
        session.add(orm)
    else:
        session.merge(orm)
    session.add_all([_document_version_to_orm(v) for v in document.versions])
    session.flush()
    return document


def save_document_version(session: Session, dv: DocumentVersion) -> DocumentVersion:
    """Upsert a version (Phase 2+); only used by human-gated paths."""
    existing = session.get(ORMDocumentVersion, (dv.document_id, dv.version))
    orm = _document_version_to_orm(dv)
    if existing is None:
        session.add(orm)
    else:
        session.merge(orm)
    session.flush()
    return dv


def set_document_version_status(
    session: Session,
    document_id: str,
    version: str,
    status: DocumentStatus,
    actor_id: str,
) -> DocumentVersion:
    """Deterministic status transition — human-gated approval (master §6).

    Draft → Approved/Rejected by an authorized human actor; a second
    transition from Approved/Rejected is rejected (master §2.5).
    """
    row = session.get(ORMDocumentVersion, (document_id, version))
    if row is None:
        raise KeyError(f"No document version {version!r} for {document_id!r}")
    current = DocumentStatus(row.status)
    if current != DocumentStatus.DRAFT:
        raise ValueError(
            f"Cannot transition {document_id}:{version} from {current.value} "
            f"— only Draft rows transition (master §2.5)"
        )
    now = int(time.time())
    if status == DocumentStatus.APPROVED:
        row.approved_by = actor_id
        row.approved_at = now
    elif status == DocumentStatus.REJECTED:
        row.rejected_by = actor_id
        row.rejected_at = now
    row.status = status.value
    row.modified_at = now
    session.flush()
    return _document_version_from_orm(row)


def get_document(session: Session, document_id: str) -> Optional[Document]:
    row = session.get(ORMDocument, document_id)
    if row is None:
        return None
    version_rows = (
        session.query(ORMDocumentVersion)
        .filter(ORMDocumentVersion.document_id == document_id)
        .all()
    )
    versions = sorted(
        (_document_version_from_orm(r) for r in version_rows),
        key=lambda v: tuple(int(p) for p in v.version[1:].split(".")),
    )
    return _document_from_orm(row, versions)


def list_documents(
    session: Session,
    doc_type: Optional[DocumentType] = None,
    status: Optional[DocumentStatus] = None,
    limit: int = 100,
) -> List[Document]:
    q = session.query(ORMDocument).order_by(ORMDocument.created_at.desc())
    if doc_type is not None:
        q = q.filter(ORMDocument.doc_type == doc_type.value)
    if status is not None:
        q = q.filter(ORMDocument.status == status.value)
    rows = q.limit(limit).all()
    out: List[Document] = []
    for r in rows:
        versions = [
            _document_version_from_orm(v)
            for v in session.query(ORMDocumentVersion)
            .filter(ORMDocumentVersion.document_id == r.document_id)
            .all()
        ]
        out.append(_document_from_orm(r, versions))
    return out


def document_exists(session: Session, document_id: str) -> bool:
    """Deterministic citation check (master §E): cited document must exist."""
    return session.get(ORMDocument, document_id) is not None


def get_document_version(
    session: Session, document_id: str, version: str
) -> Optional[DocumentVersion]:
    row = session.get(ORMDocumentVersion, (document_id, version))
    return _document_version_from_orm(row) if row else None


# ---------------------------------------------------------------------------
# CRUD — DocumentChunk (master §B)
# ---------------------------------------------------------------------------

def _document_chunk_to_orm(chunk: DocumentChunk) -> ORMDocumentChunk:
    return ORMDocumentChunk(
        chunk_id=chunk.chunk_id,
        document_id=chunk.document_id,
        document_version=chunk.document_version,
        section=chunk.section,
        page_number=chunk.page_number,
        chunk_index=chunk.chunk_index,
        text=chunk.text,
        start_offset=chunk.start_offset,
        end_offset=chunk.end_offset,
        text_hash=chunk.text_hash,
        vector_id=chunk.vector_id,
        created_at=chunk.created_at,
    )


def _document_chunk_from_orm(row: ORMDocumentChunk) -> DocumentChunk:
    return DocumentChunk(
        chunk_id=row.chunk_id,
        document_id=row.document_id,
        document_version=row.document_version,
        section=row.section,
        page_number=row.page_number,
        chunk_index=row.chunk_index,
        text=row.text,
        start_offset=row.start_offset,
        end_offset=row.end_offset,
        text_hash=row.text_hash,
        vector_id=row.vector_id,
        created_at=row.created_at,
    )


def save_document_chunks(session: Session, chunks: List[DocumentChunk]) -> List[DocumentChunk]:
    """Upsert chunks (dedup by `chunk_id`). Chunks carry provenance (master §B)."""
    for chunk in chunks:
        existing = session.get(ORMDocumentChunk, chunk.chunk_id)
        orm = _document_chunk_to_orm(chunk)
        if existing is None:
            session.add(orm)
        else:
            session.merge(orm)
    session.flush()
    return list(chunks)


def list_document_chunks(
    session: Session,
    document_id: Optional[str] = None,
    document_version: Optional[str] = None,
    limit: int = 1000,
) -> List[DocumentChunk]:
    q = session.query(ORMDocumentChunk).order_by(
        ORMDocumentChunk.document_id, ORMDocumentChunk.chunk_index
    )
    if document_id:
        q = q.filter(ORMDocumentChunk.document_id == document_id)
    if document_version:
        q = q.filter(ORMDocumentChunk.document_version == document_version)
    return [_document_chunk_from_orm(r) for r in q.limit(limit).all()]


def get_document_chunk(session: Session, chunk_id: str) -> Optional[DocumentChunk]:
    row = session.get(ORMDocumentChunk, chunk_id)
    return _document_chunk_from_orm(row) if row else None


# ---------------------------------------------------------------------------
# CRUD — HistoricalIncident (master §C — similarity only, never causation)
# ---------------------------------------------------------------------------

def _historical_incident_to_orm(hi: HistoricalIncident) -> ORMHistoricalIncident:
    return ORMHistoricalIncident(
        incident_id=hi.incident_id,
        investigation_id=hi.investigation_id,
        title=hi.title,
        summary=hi.summary,
        root_cause=hi.root_cause,
        date=hi.date,
        equipment_ids=_or(hi.equipment_ids),
        process_ids=_or(hi.process_ids),
        batch_numbers=_or(hi.batch_numbers),
        similarity_score=hi.similarity_score,
        similarity_note=hi.similarity_note,
    )


def _historical_incident_from_orm(row: ORMHistoricalIncident) -> HistoricalIncident:
    return HistoricalIncident(
        incident_id=row.incident_id,
        investigation_id=row.investigation_id,
        title=row.title,
        summary=row.summary,
        root_cause=row.root_cause,
        date=row.date,
        equipment_ids=json.loads(row.equipment_ids),
        process_ids=json.loads(row.process_ids),
        batch_numbers=json.loads(row.batch_numbers),
        similarity_score=row.similarity_score,
        similarity_note=row.similarity_note,
    )


def save_historical_incident(session: Session, incident: HistoricalIncident) -> HistoricalIncident:
    existing = session.get(ORMHistoricalIncident, incident.incident_id)
    orm = _historical_incident_to_orm(incident)
    if existing is None:
        session.add(orm)
    else:
        session.merge(orm)
    session.flush()
    return incident


def get_historical_incident(session: Session, incident_id: str) -> Optional[HistoricalIncident]:
    row = session.get(ORMHistoricalIncident, incident_id)
    return _historical_incident_from_orm(row) if row else None


def list_historical_incidents(
    session: Session,
    investigation_id: Optional[str] = None,
    limit: int = 200,
) -> List[HistoricalIncident]:
    q = session.query(ORMHistoricalIncident).order_by(ORMHistoricalIncident.date.desc())
    if investigation_id:
        q = q.filter(ORMHistoricalIncident.investigation_id == investigation_id)
    return [_historical_incident_from_orm(r) for r in q.limit(limit).all()]


# ---------------------------------------------------------------------------
# CRUD — Evidence (master §6; Phase 7 — artifact storage, deterministic for §E)
# ---------------------------------------------------------------------------

def _evidence_to_orm(evidence: Evidence) -> ORMEvidence:
    return ORMEvidence(
        evidence_id=evidence.evidence_id,
        investigation_id=evidence.investigation_id,
        document_id=evidence.document_id,
        document_version=evidence.document_version,
        page_number=evidence.page_number,
        section=evidence.section,
        exact_quote=evidence.exact_quote,
        source_hash=evidence.source_hash,
        timestamp=evidence.timestamp,
        extraction_method=evidence.extraction_method.value,
        verification_status=evidence.verification_status.value,
        confidence=evidence.confidence.value if evidence.confidence else None,
        support=evidence.support.value if evidence.support else None,
        cited_by=_or(evidence.cited_by),
        ingested_by=evidence.ingested_by,
        created_at=evidence.created_at,
    )


def _evidence_from_orm(row: ORMEvidence) -> Evidence:
    from ..domain.enums import ConfidenceLevel, EvidenceStatus, EvidenceSupport, ExtractionMethod

    return Evidence(
        evidence_id=row.evidence_id,
        investigation_id=row.investigation_id,
        document_id=row.document_id,
        document_version=row.document_version,
        page_number=row.page_number,
        section=row.section,
        exact_quote=row.exact_quote,
        source_hash=row.source_hash,
        timestamp=row.timestamp,
        extraction_method=ExtractionMethod(row.extraction_method),
        verification_status=EvidenceStatus(row.verification_status),
        confidence=ConfidenceLevel(row.confidence) if row.confidence else None,
        support=EvidenceSupport(row.support) if row.support else None,
        cited_by=json.loads(row.cited_by),
        ingested_by=row.ingested_by,
        created_at=row.created_at,
    )


def save_evidence(session: Session, evidence: Evidence) -> Evidence:
    existing = session.get(ORMEvidence, evidence.evidence_id)
    orm = _evidence_to_orm(evidence)
    if existing is None:
        session.add(orm)
    else:
        session.merge(orm)
    session.flush()
    return evidence


def list_evidence(session: Session, investigation_id: str, limit: int = 500) -> List[Evidence]:
    q = (
        session.query(ORMEvidence)
        .filter(ORMEvidence.investigation_id == investigation_id)
        .order_by(ORMEvidence.created_at, ORMEvidence.evidence_id)
    )
    return [_evidence_from_orm(r) for r in q.limit(limit).all()]


def get_evidence(session: Session, evidence_id: str) -> Optional[Evidence]:
    row = session.get(ORMEvidence, evidence_id)
    return _evidence_from_orm(row) if row else None


def evidence_exists(session: Session, evidence_id: str) -> bool:
    """Deterministic citation check (master §E: cited evidence must exist)."""
    return session.get(ORMEvidence, evidence_id) is not None


# ---------------------------------------------------------------------------
# CRUD — TimelineEvent (master §6; Phase 7)
# ---------------------------------------------------------------------------

def _timeline_event_to_orm(event: TimelineEvent) -> ORMTimelineEvent:
    return ORMTimelineEvent(
        event_id=event.event_id,
        investigation_id=event.investigation_id,
        event_type=event.event_type,
        description=event.description,
        event_time=event.event_time,
        timezone=event.timezone,
        source_ref=event.source_ref,
        evidence_ids=_or(event.evidence_ids),
        is_conflicting=event.is_conflicting,
        entity=event.entity,
        parameter=event.parameter,
        value=event.value,
        unit=event.unit,
        source_agent_id=event.source_agent_id,
        created_at=event.created_at,
    )


def _timeline_event_from_orm(row: ORMTimelineEvent) -> TimelineEvent:
    return TimelineEvent(
        event_id=row.event_id,
        investigation_id=row.investigation_id,
        event_type=row.event_type,
        description=row.description,
        event_time=row.event_time,
        timezone=row.timezone,
        source_ref=row.source_ref,
        evidence_ids=json.loads(row.evidence_ids),
        is_conflicting=bool(row.is_conflicting),
        entity=getattr(row, "entity", None),
        parameter=getattr(row, "parameter", None),
        value=getattr(row, "value", None),
        unit=getattr(row, "unit", None),
        source_agent_id=row.source_agent_id,
        created_at=row.created_at,
    )


def save_timeline_event(session: Session, event: TimelineEvent) -> TimelineEvent:
    existing = session.get(ORMTimelineEvent, event.event_id)
    orm = _timeline_event_to_orm(event)
    if existing is None:
        session.add(orm)
    else:
        session.merge(orm)
    session.flush()
    return event


def list_timeline_events(
    session: Session, investigation_id: Optional[str] = None, limit: int = 500
) -> List[TimelineEvent]:
    q = session.query(ORMTimelineEvent)
    if investigation_id:
        q = q.filter(ORMTimelineEvent.investigation_id == investigation_id)
    return [_timeline_event_from_orm(r) for r in q.order_by(ORMTimelineEvent.created_at).limit(limit).all()]


def get_timeline_event(session: Session, event_id: str) -> Optional[TimelineEvent]:
    row = session.get(ORMTimelineEvent, event_id)
    return _timeline_event_from_orm(row) if row else None


# ---------------------------------------------------------------------------
# CRUD — RootCauseHypothesis (master §6; Phase 7)
# ---------------------------------------------------------------------------

def _hypothesis_to_orm(hypothesis: RootCauseHypothesis) -> ORMRootCauseHypothesis:
    return ORMRootCauseHypothesis(
        hypothesis_id=hypothesis.hypothesis_id,
        investigation_id=hypothesis.investigation_id,
        rank=hypothesis.rank,
        description=hypothesis.description,
        method=hypothesis.method.value,
        status=hypothesis.status.value,
        supporting_evidence_ids=_or(hypothesis.supporting_evidence_ids),
        contradicting_evidence_ids=_or(hypothesis.contradicting_evidence_ids),
        assumptions=_or(hypothesis.assumptions),
        confidence_assessment=hypothesis.confidence_assessment.value,
        missing_information=_or(hypothesis.missing_information),
        reasoning_summary=hypothesis.reasoning_summary,
        source_agent_id=hypothesis.source_agent_id,
        created_at=hypothesis.created_at,
    )


def _hypothesis_from_orm(row: ORMRootCauseHypothesis) -> RootCauseHypothesis:
    from ..domain.enums import ConfidenceLevel, HypothesisStatus, Methodology

    return RootCauseHypothesis(
        hypothesis_id=row.hypothesis_id,
        investigation_id=row.investigation_id,
        rank=row.rank,
        description=row.description,
        method=Methodology(row.method),
        status=HypothesisStatus(row.status),
        supporting_evidence_ids=json.loads(row.supporting_evidence_ids),
        contradicting_evidence_ids=json.loads(row.contradicting_evidence_ids),
        assumptions=json.loads(row.assumptions),
        confidence_assessment=ConfidenceLevel(row.confidence_assessment),
        missing_information=json.loads(row.missing_information),
        reasoning_summary=row.reasoning_summary,
        source_agent_id=row.source_agent_id,
        created_at=row.created_at,
    )


def save_root_cause_hypothesis(session: Session, hypothesis: RootCauseHypothesis) -> RootCauseHypothesis:
    existing = session.get(ORMRootCauseHypothesis, hypothesis.hypothesis_id)
    orm = _hypothesis_to_orm(hypothesis)
    if existing is None:
        session.add(orm)
    else:
        session.merge(orm)
    session.flush()
    return hypothesis


def get_root_cause_hypothesis(session: Session, hypothesis_id: str) -> Optional[RootCauseHypothesis]:
    row = session.get(ORMRootCauseHypothesis, hypothesis_id)
    return _hypothesis_from_orm(row) if row else None


def list_root_cause_hypotheses(
    session: Session, investigation_id: Optional[str] = None, limit: int = 100
) -> List[RootCauseHypothesis]:
    q = session.query(ORMRootCauseHypothesis)
    if investigation_id:
        q = q.filter(ORMRootCauseHypothesis.investigation_id == investigation_id)
    return [_hypothesis_from_orm(r) for r in q.order_by(ORMRootCauseHypothesis.rank).limit(limit).all()]


# ---------------------------------------------------------------------------
# CRUD — CAPARecommendation (master §6/§F; Phase 7)
# ---------------------------------------------------------------------------

def _capa_to_orm(recommendation: CAPARecommendation) -> ORMCAPARecommendation:
    return ORMCAPARecommendation(
        capa_id=recommendation.capa_id,
        investigation_id=recommendation.investigation_id,
        hypothesis_id=recommendation.hypothesis_id,
        action_type=recommendation.action_type.value,
        description=recommendation.description,
        expected_outcome=recommendation.expected_outcome,
        risk_considerations=recommendation.risk_considerations,
        effectiveness_check=recommendation.effectiveness_check,
        verification_method=recommendation.verification_method,
        responsible_role=recommendation.responsible_role,
        sop_references=_or([r.model_dump() for r in recommendation.sop_references]),
        supporting_evidence_ids=_or(recommendation.supporting_evidence_ids),
        approval_status=recommendation.approval_status.value,
        approved_by=recommendation.approved_by,
        approved_at=recommendation.approved_at,
        rejected_by=recommendation.rejected_by,
        rejected_at=recommendation.rejected_at,
        notes=recommendation.notes,
        created_at=recommendation.created_at,
    )


def _capa_from_orm(row: ORMCAPARecommendation) -> CAPARecommendation:
    from ..domain.enums import ApprovalStatus, CAPAActionType

    return CAPARecommendation(
        capa_id=row.capa_id,
        investigation_id=row.investigation_id,
        hypothesis_id=row.hypothesis_id,
        action_type=CAPAActionType(row.action_type),
        description=row.description,
        expected_outcome=row.expected_outcome,
        risk_considerations=row.risk_considerations,
        effectiveness_check=row.effectiveness_check,
        verification_method=row.verification_method,
        responsible_role=row.responsible_role,
        sop_references=[SOPReference(**d) for d in json.loads(row.sop_references)],
        supporting_evidence_ids=json.loads(row.supporting_evidence_ids),
        approval_status=ApprovalStatus(row.approval_status),
        approved_by=row.approved_by,
        approved_at=row.approved_at,
        rejected_by=row.rejected_by,
        rejected_at=row.rejected_at,
        notes=row.notes,
        created_at=row.created_at,
    )


def save_capa_recommendation(session: Session, recommendation: CAPARecommendation) -> CAPARecommendation:
    existing = session.get(ORMCAPARecommendation, recommendation.capa_id)
    orm = _capa_to_orm(recommendation)
    if existing is None:
        session.add(orm)
    else:
        session.merge(orm)
    session.flush()
    return recommendation


def get_capa_recommendation(session: Session, capa_id: str) -> Optional[CAPARecommendation]:
    row = session.get(ORMCAPARecommendation, capa_id)
    return _capa_from_orm(row) if row else None


def list_capa_recommendations(
    session: Session,
    investigation_id: Optional[str] = None,
    hypothesis_id: Optional[str] = None,
    limit: int = 200,
) -> List[CAPARecommendation]:
    q = session.query(ORMCAPARecommendation).order_by(ORMCAPARecommendation.created_at)
    if investigation_id:
        q = q.filter(ORMCAPARecommendation.investigation_id == investigation_id)
    if hypothesis_id:
        q = q.filter(ORMCAPARecommendation.hypothesis_id == hypothesis_id)
    return [_capa_from_orm(r) for r in q.limit(limit).all()]


# ---------------------------------------------------------------------------
# CRUD — InvestigationReport (master §6; Phase 7)
# ---------------------------------------------------------------------------

def _report_to_orm(report: InvestigationReport) -> ORMInvestigationReport:
    return ORMInvestigationReport(
        report_id=report.report_id,
        investigation_id=report.investigation_id,
        status=report.status.value,
        generated_at=report.generated_at,
        generated_by=report.generated_by,
        version=report.version,
        content=report.content,
        content_hash=report.content_hash,
        approved_by=report.approved_by,
        approved_at=report.approved_at,
        superseded_by=report.superseded_by,
    )


def _report_from_orm(row: ORMInvestigationReport) -> InvestigationReport:
    from ..domain.enums import ReportStatus

    return InvestigationReport(
        report_id=row.report_id,
        investigation_id=row.investigation_id,
        status=ReportStatus(row.status),
        generated_at=row.generated_at,
        generated_by=row.generated_by,
        version=row.version,
        content=row.content,
        content_hash=row.content_hash,
        approved_by=row.approved_by,
        approved_at=row.approved_at,
        superseded_by=row.superseded_by,
    )


def save_investigation_report(session: Session, report: InvestigationReport) -> InvestigationReport:
    existing = session.get(ORMInvestigationReport, report.report_id)
    orm = _report_to_orm(report)
    if existing is None:
        session.add(orm)
    else:
        session.merge(orm)
    session.flush()
    return report


def get_investigation_report(session: Session, report_id: str) -> Optional[InvestigationReport]:
    row = session.get(ORMInvestigationReport, report_id)
    return _report_from_orm(row) if row else None


def list_investigation_reports(
    session: Session, investigation_id: Optional[str] = None, limit: int = 100
) -> List[InvestigationReport]:
    q = session.query(ORMInvestigationReport)
    if investigation_id:
        q = q.filter(ORMInvestigationReport.investigation_id == investigation_id)
    return [_report_from_orm(r) for r in q.order_by(ORMInvestigationReport.generated_at.desc()).limit(limit).all()]

# ---------------------------------------------------------------------------
# LLM Shadow outputs (Milestone B) - separate from operational state
# ---------------------------------------------------------------------------

class ORMLLMShadowOutput(Base):
    __tablename__ = "llm_shadow_outputs"

    shadow_id = Column(String, primary_key=True)
    investigation_id = Column(String, index=True, nullable=True)
    agent_name = Column(String, nullable=False)
    output_type = Column(String, nullable=False)
    model = Column(String, nullable=True)
    called = Column(Integer, default=0, nullable=False)
    valid_json = Column(Integer, default=0, nullable=False)
    pydantic_valid = Column(Integer, default=0, nullable=False)
    fully_grounded = Column(Integer, default=0, nullable=False)
    latency = Column(Float, nullable=True)
    payload = Column(String, nullable=False)
    created_at = Column(Integer, nullable=False)

    def __init__(self, **kw):
        super().__init__(**kw)


def save_llm_shadow(session: Session, shadow_id: str, record: Dict, investigation_id: Optional[str]) -> None:
    import json as _json
    import time as _time
    session.add(ORMLLMShadowOutput(
        shadow_id=shadow_id,
        investigation_id=investigation_id,
        agent_name=record.get("agent_name", ""),
        output_type=record.get("output_type", ""),
        model=(record.get("model") or "") if record.get("model") is not None else None,
        called=int(bool(record.get("called"))),
        valid_json=int(bool(record.get("valid_json"))),
        pydantic_valid=int(bool(record.get("pydantic_valid"))),
        fully_grounded=int(bool((record.get("grounding") or {}).get("fully_grounded"))),
        latency=record.get("latency"),
        payload=_json.dumps(record, default=str),
        created_at=int(_time.time()),
    ))
    session.flush()


def list_llm_shadows(session: Session, investigation_id: Optional[str] = None, limit: int = 500):
    q = session.query(ORMLLMShadowOutput)
    if investigation_id:
        q = q.filter(ORMLLMShadowOutput.investigation_id == investigation_id)
    return q.order_by(ORMLLMShadowOutput.created_at.desc()).limit(limit).all()


# ---------------------------------------------------------------------------
# Idempotency records (approval retries) - scoped per operation/resource/actor
# ---------------------------------------------------------------------------

class ORMIdempotencyRecord(Base):
    __tablename__ = "idempotency_records"

    record_key = Column(String, primary_key=True)
    operation = Column(String, nullable=False)
    investigation_id = Column(String, nullable=False, index=True)
    actor_id = Column(String, nullable=False)
    request_hash = Column(String, nullable=False)
    response = Column(String, nullable=False)
    created_at = Column(Integer, nullable=False)


def get_idempotency_record(session: Session, record_key: str) -> Optional["ORMIdempotencyRecord"]:
    return session.get(ORMIdempotencyRecord, record_key)


def save_idempotency_record(
    session: Session,
    record_key: str,
    operation: str,
    investigation_id: str,
    actor_id: str,
    request_hash: str,
    response: str,
) -> None:
    import time as _time

    session.add(ORMIdempotencyRecord(
        record_key=record_key,
        operation=operation,
        investigation_id=investigation_id,
        actor_id=actor_id,
        request_hash=request_hash,
        response=response,
        created_at=int(_time.time()),
    ))
    session.flush()


# ---------------------------------------------------------------------------
# Local accounts (pilot authentication; password hash is never reversible)
# ---------------------------------------------------------------------------

class ORMLocalUser(Base):
    __tablename__ = "local_users"

    username = Column(String, primary_key=True)
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False)
    disabled = Column(Boolean, default=False, nullable=False)
    created_at = Column(Integer, nullable=False)
    updated_at = Column(Integer, nullable=False)


def upsert_local_user(
    session: Session, username: str, password_hash: str, role: str, disabled: bool = False
) -> None:
    import time as _time

    now = int(_time.time())
    existing = session.get(ORMLocalUser, username)
    if existing is None:
        session.add(ORMLocalUser(username=username, password_hash=password_hash, role=role,
                                 disabled=disabled, created_at=now, updated_at=now))
    else:
        existing.password_hash = password_hash
        existing.role = role
        existing.disabled = disabled
        existing.updated_at = now
    session.flush()


def get_local_user(session: Session, username: str) -> Optional["ORMLocalUser"]:
    return session.get(ORMLocalUser, username)


def list_local_users(session: Session) -> List["ORMLocalUser"]:
    return session.query(ORMLocalUser).order_by(ORMLocalUser.username).all()


# ---------------------------------------------------------------------------
# External identities (OIDC): explicit admin-controlled linking
# ---------------------------------------------------------------------------

class ORMExternalIdentity(Base):
    __tablename__ = "external_identities"

    issuer = Column(String, primary_key=True)
    subject = Column(String, primary_key=True)
    username = Column(String, nullable=False, index=True)
    role = Column(String, nullable=False)
    disabled = Column(Boolean, default=False, nullable=False)
    created_at = Column(Integer, nullable=False)


def upsert_external_identity(
    session: Session, issuer: str, subject: str, username: str, role: str, disabled: bool = False
) -> None:
    import time as _time

    existing = session.get(ORMExternalIdentity, (issuer, subject))
    now = int(_time.time())
    if existing is None:
        session.add(ORMExternalIdentity(issuer=issuer, subject=subject, username=username,
                                        role=role, disabled=disabled, created_at=now))
    else:
        if existing.username != username:
            raise ValueError("external subject is already linked to another internal user")
        existing.role = role
        existing.disabled = disabled
    session.flush()


def get_external_identity(session: Session, issuer: str, subject: str) -> Optional["ORMExternalIdentity"]:
    return session.get(ORMExternalIdentity, (issuer, subject))
