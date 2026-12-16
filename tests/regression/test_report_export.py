"""Gate B: PDF/DOCX export from persisted canonical report data."""
from __future__ import annotations

import io
import zipfile
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from pharmaguard.main import app

OWNER = {"X-Actor-Id": "export-owner@x", "X-Actor-Role": "qa_investigator"}
OTHER = {"X-Actor-Id": "someone-else@x", "X-Actor-Role": "qa_investigator"}

STAGES = ["run-analysis", "run-retrieval", "run-historical", "run-timeline",
          "run-rca", "run-verify", "run-capa", "run-sop-consistency", "run-report"]


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def investigation(client):
    ids = []
    for name, body in [
        ("SOP-ENV-001.txt", b"SOP-ENV-001: storage temperature must remain within 20-25 C."),
        ("DEV-EXPORT-001.txt", b"Deviation: T-101 reported 28.4 C at 2026-11-02 10:05:00; "
                               b"limit is 25.0 C. Monitoring complete: full 24h period."),
    ]:
        r = client.post("/documents", files={"file": (name, body, "text/plain")}, headers=OWNER)
        assert r.status_code == 200, r.text
        ids.append(r.json()["document_id"])
    created = client.post("/investigments", json={
        "title": "Export validation investigation (synthetic)",
        "description": "Deviation: T-101 28.4 C above limit.",
        "priority": 3, "document_ids": ids,
    }, headers=OWNER)
    inv_id = created.json()["investigation_id"]
    client.post(f"/investigments/{inv_id}/documents", json={"document_ids": ids}, headers=OWNER)
    for stage in STAGES:
        r = client.post(f"/investigments/{inv_id}/{stage}", headers=OWNER)
        assert r.status_code == 200, (stage, r.text)
    return inv_id


def _pdf_text(data: bytes) -> str:
    import fitz

    doc = fitz.open("pdf", data)
    assert doc.page_count >= 1
    text = "\n".join(page.get_text() for page in doc)
    doc.close()
    return text


def test_pdf_export_is_real_and_cited(client, investigation):
    r = client.get(f"/investigments/{investigation}/report.pdf", headers=OWNER)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert "attachment" in r.headers.get("content-disposition", "")
    assert r.content.startswith(b"%PDF")
    text = _pdf_text(r.content)
    for expected in ["PharmaGuard AI", investigation, "DRAFT", "Register Evidence",
                     "Hipotesis RCA", "Usulan CAPA", "Integrity Manifest", "Halaman 1 dari"]:
        assert expected in text, expected
    assert "EV-" in text


def test_docx_export_is_real_editable_document(client, investigation):
    r = client.get(f"/investigments/{investigation}/report.docx", headers=OWNER)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert zipfile.is_zipfile(io.BytesIO(r.content))
    archive = zipfile.ZipFile(io.BytesIO(r.content))
    names = set(archive.namelist())
    assert "word/document.xml" in names
    xml = archive.read("word/document.xml")
    assert b"<w:tbl>" in xml, "DOCX must contain real editable tables"
    root = ET.fromstring(xml)
    text = "".join(node.text or "" for node in root.iter() if node.tag.endswith("}t"))
    for expected in ["PharmaGuard AI", investigation, "DRAFT", "Register Evidence", "Integrity Manifest"]:
        assert expected in text, expected
    from docx import Document as Docx

    doc = Docx(io.BytesIO(r.content))
    assert len(doc.tables) >= 5
    assert any("PharmaGuard AI" in p.text for p in doc.paragraphs)


def test_export_requires_ownership(client, investigation):
    r = client.get(f"/investigments/{investigation}/report.pdf", headers=OTHER)
    assert r.status_code == 403
    r = client.get(f"/investigments/{investigation}/report.docx", headers=OTHER)
    assert r.status_code == 403


def test_export_unknown_investigation(client):
    assert client.get("/investigments/INV-NOPE/report.pdf", headers=OWNER).status_code == 404


def test_export_without_report(client):
    up = client.post("/documents", files={
        "file": ("x.txt", b"Deviation: T-101 reported 28.4 C.", "text/plain")}, headers=OWNER)
    doc = up.json()["document_id"]
    inv = client.post("/investigments", json={
        "title": "no report", "description": "synthetic", "priority": 3, "document_ids": [doc]},
        headers=OWNER).json()["investigation_id"]
    r = client.get(f"/investigments/{inv}/report.pdf", headers=OWNER)
    assert r.status_code == 404
    assert "Report not generated" in r.json()["detail"]


def test_export_citation_integrity(client, investigation):
    from pharmaguard.storage.sqlite import get_evidence, session_scope

    with session_scope() as session:
        from pharmaguard.storage.sqlite import list_root_cause_hypotheses

        for hyp in list_root_cause_hypotheses(session, investigation):
            for eid in hyp.supporting_evidence_ids + hyp.contradicting_evidence_ids:
                stored = get_evidence(session, eid)
                assert stored is not None, f"dangling evidence {eid}"
                assert stored.investigation_id == investigation, f"foreign evidence {eid}"
