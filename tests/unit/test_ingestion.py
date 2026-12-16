"""Unit tests — Document Intelligence (master §A, §3.2, §8)."""

from __future__ import annotations

import csv
from pathlib import Path

import docx
import fitz
import pytest

from pharmaguard.domain.enums import DocumentStatus, DocumentType
from pharmaguard.domain.ids import new_id, sha256_of
from pharmaguard.ingestion import (
    ingest_file,
    validate_upload,
    file_sha256,
    IngestionError,
)
from pharmaguard.ingestion.loaders import pick_loader
from pharmaguard.ingestion.versioning import next_version


def _make_pdf(path: Path, text: str = "Deviation observed during Campaign C42.") -> Path:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    doc.save(str(path))
    doc.close()
    return path


class TestPdfLoader:
    def test_extracts_text_and_pages(self, tmp_path):
        from pharmaguard.ingestion.loaders import PyMuPdfLoader

        pdf = _make_pdf(tmp_path / "doc.pdf", text="Deviation observed during Campaign C42.")
        parsed = PyMuPdfLoader().load(pdf)
        assert "Deviation observed during Campaign C42." in parsed.text
        assert parsed.page_count == 1
        assert parsed.byte_size == pdf.stat().st_size
        assert parsed.source_path == str(pdf)


class TestDocxLoader:
    def test_extracts_paragraphs(self, tmp_path):
        from pharmaguard.ingestion.loaders import DocxLoader

        path = tmp_path / "b.docx"
        d = docx.Document()
        d.add_paragraph("Batch C42 deviation observed during filling")
        d.save(str(path))
        parsed = DocxLoader().load(path)
        assert "Batch C42 deviation observed during filling" in parsed.text
        assert parsed.extension == ".docx"


class TestCsvLoader:
    def test_extracts_rows(self, tmp_path):
        from pharmaguard.ingestion.loaders import CsvLoader

        csv_path = tmp_path / "log.csv"
        with open(csv_path, "w", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["time", "event"])
            writer.writerow(["2026-11-21 10:00", "deviation observed"])
        parsed = CsvLoader().load(csv_path)
        assert "deviation observed" in parsed.text


class TestRegistry:
    def test_pick_loader_supported(self):
        assert pick_loader(".pdf").extension == ".pdf"
        assert pick_loader(".DOCX").extension == ".docx"  # case-insensitive

    def test_pick_loader_unsupported_fails_closed(self):
        with pytest.raises(IngestionError):
            pick_loader(".exe")


class TestValidateUpload:
    def test_rejects_missing(self, tmp_path):
        with pytest.raises(IngestionError):
            validate_upload(tmp_path / "missing.pdf", _FakeSettings())

    def test_rejects_disallowed_extension(self, tmp_path):
        p = tmp_path / "evil.exe"
        p.write_bytes(b"MZ")
        with pytest.raises(IngestionError):
            validate_upload(p, _FakeSettings())

    def test_accepts(self, tmp_path):
        p = tmp_path / "ok.pdf"
        p.write_bytes(b"PDF")
        assert validate_upload(p, _FakeSettings()) == p


class _FakeSettings:
    allowed_upload_types = [".pdf", ".docx", ".csv", ".txt"]
    max_upload_size_mb = 10


class TestPipeline:
    def test_ingest_pdf(self, tmp_path):
        pdf = _make_pdf(tmp_path / "doc.pdf")
        result = ingest_file(pdf)
        doc = result.document
        assert doc.doc_type == DocumentType.OTHER  # "doc.pdf" — no keywords
        assert doc.versions[0].version == "v1.0"
        assert doc.versions[0].status == DocumentStatus.DRAFT
        assert doc.versions[0].sha256 == file_sha256(pdf)
        assert doc.is_authoritative_sop is False  # master §8
        assert len(result.chunks) >= 1

    def test_ingest_unsupported_fails_closed(self, tmp_path):
        p = tmp_path / "evil.exe"
        p.write_bytes(b"MZ\x90\x00")
        with pytest.raises(IngestionError):
            ingest_file(p)

    def test_ingest_missing_fails_closed(self, tmp_path):
        with pytest.raises(IngestionError):
            ingest_file(tmp_path / "nope.pdf")
