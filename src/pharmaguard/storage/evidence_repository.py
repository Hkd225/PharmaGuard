"""EvidenceRepository — canonical evidence identity (master §F2 — remediation).

ID-space contract (master §F2 — no interchangeability, no string guessing):

- ``DocumentID`` — uploaded document (``DOC-*``).
- ``ChunkID`` — retrieved source chunk (``CH-*``) — provenance only.
- ``EvidenceID`` — canonical record (``EV-*``) — THE identity used by
  ``TimelineEvent.evidence_ids``, ``RootCauseHypothesis.supporting_evidence_ids``,
  ``CAPARecommendation.supporting_evidence_ids``, and the verification engine.
- ``HistoricalIncidentID`` — separate space (``HI-*``); never substituted.

``materialize(chunk, investigation_id)`` idempotently returns the canonical
Evidence record for a retrieved chunk — matched by the deterministic source
hash (``Evidence.source_hash``, master §2.4) — never by ID guessing or
prefix replacement (master §F2 "Do not solve the issue with string-prefix
replacement or unsafe ID conversion").
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from ..domain.ids import new_id
from ..domain.models.document_chunk import DocumentChunk
from ..domain.models.evidence import Evidence
from ..storage.sqlite import ORMEvidence, _evidence_from_orm, get_document_chunk, save_evidence


class EvidenceRepository:
    """Canonical evidence identity service (master §F2 — remediation)."""

    def __init__(self, session: Session):
        self._session = session

    def materialize(
        self, chunk: DocumentChunk, investigation_id: str
    ) -> Evidence:
        """Return the canonical Evidence record for a retrieved chunk.

        Idempotent within an investigation: looks up an existing record by the
        deterministic identity (document + version + exact quote) scoped to the
        given investigation; never by ID guessing. Evidence owned by another
        investigation is never reused — that would break ownership and create
        dangling citations in the current investigation.
        """
        probe = Evidence(
            evidence_id=new_id("EV"),
            investigation_id=investigation_id,
            document_id=chunk.document_id,
            document_version=chunk.document_version,
            page_number=chunk.page_number,
            section=chunk.section,
            exact_quote=chunk.text,
        )
        row = (
            self._session.query(ORMEvidence)
            .filter(
                ORMEvidence.investigation_id == investigation_id,
                ORMEvidence.document_id == chunk.document_id,
                ORMEvidence.document_version == chunk.document_version,
                ORMEvidence.exact_quote == chunk.text,
            )
            .first()
        )
        if row is not None:
            return _evidence_from_orm(row)
        save_evidence(self._session, probe)
        return probe

    def materialize_chunk_id(
        self, chunk_id: str, investigation_id: str
    ) -> Optional[Evidence]:
        """Resolve a ``CH-*`` chunk id to its canonical ``EV-*`` record (F2)."""
        chunk = get_document_chunk(self._session, chunk_id)
        if chunk is None:
            return None
        return self.materialize(chunk, investigation_id)

    def resolve(self, evidence_id: str) -> Optional[Evidence]:
        """Resolve a canonical EvidenceID to its record (F2 invariants)."""
        from ..storage.sqlite import get_evidence

        return get_evidence(self._session, evidence_id)
