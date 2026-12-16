"""Regression for defects found in the final stabilization audit.

DEF-03: list_documents returned no versions (version_count always 0).
DEF-04: a failed AgentOutput still advanced the investigation workflow.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from pharmaguard.domain.contracts import AgentOutput
from pharmaguard.main import app
from pharmaguard.domain.enums import DocumentStatus, DocumentType
from pharmaguard.domain.ids import sha256_of
from pharmaguard.domain.models import Document, DocumentVersion
from pharmaguard.storage.sqlite import (
    get_investigation,
    list_documents,
    save_document,
    session_scope,
)


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def test_uc_doc_list_reports_version_count(db_session):
    doc_id = "DOC-VER-COUNT"
    dv = DocumentVersion(
        document_id=doc_id, version="v1.0", status=DocumentStatus.DRAFT,
        title="Synthetic versioned doc", doc_type=DocumentType.SOP,
        source_path="synthetic/v.pdf", storage_path="synthetic/v.pdf",
        sha256=sha256_of("content"), byte_size=7,
    )
    save_document(db_session, Document(
        document_id=doc_id, name="v.pdf", title="Synthetic versioned doc",
        doc_type=DocumentType.SOP, owner_role="qa_investigator",
        versions=[dv], status=DocumentStatus.DRAFT,
    ))
    listed = [d for d in list_documents(db_session, limit=10000) if d.document_id == doc_id]
    assert listed and len(listed[0].versions) == 1
    assert listed[0].current_version.version == "v1.0"


def test_failed_stage_does_not_advance_workflow(client, monkeypatch):
    from pharmaguard.agents.document_analysis import DocumentAnalysisAgent

    def _failed(self, *args, **kwargs):
        return AgentOutput.from_agent(
            self.name, self.output_type, {"error": "injected failure"},
            status="failed", error="injected failure", validator="Injected",
        )

    monkeypatch.setattr(DocumentAnalysisAgent, "run", _failed)

    up = client.post("/documents", files={
        "file": ("note.txt", b"Deviation observed: T-101 reported 28.4 C; limit 25.0 C.",
                 "text/plain")})
    doc_id = up.json()["document_id"]
    created = client.post("/investigments", json={
        "title": "fail-closed", "description": "synthetic", "priority": 3,
        "document_ids": [doc_id],
    })
    inv_id = created.json()["investigation_id"]
    client.post(f"/investigments/{inv_id}/documents", json={"document_ids": [doc_id]})

    resp = client.post(f"/investigments/{inv_id}/run-analysis")
    assert resp.status_code == 500, resp.text
    with session_scope() as s:
        inv = get_investigation(s, inv_id)
    assert inv.status == "document_collection", "failed stage must not advance state"
