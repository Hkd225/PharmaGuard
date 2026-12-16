"""PG-E2E-01: associating documents must persist on the investigation."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from pharmaguard.main import app

ACTOR = {"X-Actor-Id": "inv@x", "X-Actor-Role": "qa_investigator"}


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def test_association_persists_document_ids(client):
    up = client.post("/documents", files={
        "file": ("note.txt", b"Deviation: T-101 reported 28.4 C; limit 25.0 C.", "text/plain"),
    }, headers=ACTOR)
    assert up.status_code == 200, up.text
    doc_id = up.json()["document_id"]

    created = client.post("/investigments", json={
        "title": "association persistence", "description": "synthetic", "priority": 3,
    }, headers=ACTOR)
    inv_id = created.json()["investigation_id"]
    assert created.json()["document_ids"] == []

    assoc = client.post(f"/investigments/{inv_id}/documents",
                        json={"document_ids": [doc_id]}, headers=ACTOR)
    assert assoc.status_code == 200, assoc.text
    assert assoc.json()["status"] == "document_collection"

    # Read back from the database through the API (not the in-memory object).
    fetched = client.get(f"/investigments/{inv_id}", headers=ACTOR)
    assert fetched.json()["document_ids"] == [doc_id]

    # And the artifacts view used by agents sees the same association.
    artifacts = client.get(f"/investigments/{inv_id}/artifacts", headers=ACTOR)
    assert artifacts.json()["investigation"]["document_ids"] == [doc_id]
