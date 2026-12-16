"""Storage — Phase 2: documents + document_versions (master §6, §8, §A)."""

import pytest

from pharmaguard.domain.enums import DocumentStatus, DocumentType
from pharmaguard.domain.ids import sha256_of
from pharmaguard.domain.models import Document, DocumentVersion
from pharmaguard.storage.sqlite import (
    document_exists,
    get_document,
    get_document_version,
    list_documents,
    save_document,
    save_document_version,
    set_document_version_status,
)


def _document(
    document_id: str = "DOC-A", version: str = "v1.0", status: DocumentStatus = DocumentStatus.DRAFT
) -> Document:
    dv = DocumentVersion(
        document_id=document_id,
        version=version,
        status=status,
        title="Test SOP",
        doc_type=DocumentType.SOP,
        source_path="D:/pharmaguard-ai/data/original_documents/sop_v1.pdf",
        storage_path="D:/pharmaguard-ai/data/original_documents/sop_v1.pdf",
        sha256=sha256_of("sop"),
        byte_size=512,
        page_count=1,
        section_count=1,
    )
    return Document(
        document_id=document_id,
        name="sop.pdf",
        title="Test SOP",
        doc_type=DocumentType.SOP,
        owner_role="qa_reviewer",
        versions=[dv],
        status=status,
    )


class TestDocumentStorage:
    def test_save_and_get_document(self, db_session):
        doc = _document()
        save_document(db_session, doc)
        got = get_document(db_session, doc.document_id)
        assert got is not None
        assert got.versions[0].version == "v1.0"
        assert got.versions[0].sha256 == doc.versions[0].sha256
        assert got.is_authoritative_sop is False  # master §8: uploads not authoritative
        assert got.doc_type == DocumentType.SOP

    def test_document_exists_and_list(self, db_session):
        save_document(db_session, _document())
        assert document_exists(db_session, "DOC-A")
        assert not document_exists(db_session, "DOC-MISSING")
        listed = [d.document_id for d in list_documents(db_session, doc_type=DocumentType.SOP)]
        assert "DOC-A" in listed

    def test_get_document_version(self, db_session):
        save_document(db_session, _document())
        v = get_document_version(db_session, "DOC-A", "v1.0")
        assert v is not None
        assert v.sha256 == sha256_of("sop")
        assert get_document_version(db_session, "DOC-A", "v9.9") is None

    def test_version_approval_transitions(self, db_session):
        save_document(db_session, _document())
        approved = set_document_version_status(
            db_session, "DOC-A", "v1.0", DocumentStatus.APPROVED, "qa@x.com"
        )
        assert approved.status == DocumentStatus.APPROVED
        assert approved.approved_by == "qa@x.com"
        doc = get_document(db_session, "DOC-A")
        assert doc is not None and doc.is_authoritative_sop is True  # master §8
        # Only Draft rows transition (master §2.5): a second approve raises.
        with pytest.raises(ValueError):
            set_document_version_status(
                db_session, "DOC-A", "v1.0", DocumentStatus.APPROVED, "qa2@x.com"
            )

    def test_save_document_version_upsert(self, db_session):
        save_document(db_session, _document())
        dv2 = DocumentVersion(
            document_id="DOC-A",
            version="v1.1",
            title="Test SOP",
            doc_type=DocumentType.SOP,
            source_path="D:/x",
            storage_path="D:/y",
            sha256=sha256_of("sop2"),
            byte_size=600,
        )
        save_document_version(db_session, dv2)
        got = get_document_version(db_session, "DOC-A", "v1.1")
        assert got is not None and got.byte_size == 600
