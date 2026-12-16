"""F2 ownership regression — materialize must not reuse evidence across investigations."""

from __future__ import annotations

from pharmaguard.domain.ids import sha256_of
from pharmaguard.domain.models import DocumentChunk
from pharmaguard.storage.evidence_repository import EvidenceRepository
from pharmaguard.storage.sqlite import get_evidence


def _chunk(text: str) -> DocumentChunk:
    return DocumentChunk(
        chunk_id="CH-OWN", document_id="DOC-OWN", document_version="v1.0",
        section=None, chunk_index=0, text=text, text_hash=sha256_of(text),
    )


def test_materialize_scoped_to_investigation(db_session):
    text = "Deviation observed at 2026-11-21 10:00:00; T-101 reported 26.1C."
    chunk = _chunk(text)
    repo = EvidenceRepository(db_session)

    first = repo.materialize(chunk, "INV-A")
    assert first is not None and first.evidence_id.startswith("EV-")
    assert get_evidence(db_session, first.evidence_id).investigation_id == "INV-A"

    # Same document/version/quote, different investigation: a NEW canonical
    # evidence record must be created — never reuse INV-A's evidence.
    second = repo.materialize(chunk, "INV-B")
    assert second is not None and second.evidence_id.startswith("EV-")
    assert second.evidence_id != first.evidence_id
    assert get_evidence(db_session, second.evidence_id).investigation_id == "INV-B"

    # Same investigation again: idempotent reuse of its own evidence.
    again = repo.materialize(chunk, "INV-B")
    assert again.evidence_id == second.evidence_id
