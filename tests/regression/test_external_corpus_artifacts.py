"""Integrity of the external public corpus artifacts.

Checks the recorded manifest and evaluation; it does not re-download sources.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import pytest

CORPUS = Path(__file__).resolve().parents[2] / "pharmaguard_external_validation_corpus_v1"
MANIFEST = CORPUS / "manifest"
SOURCES = MANIFEST / "sources.csv"


def _rows():
    with SOURCES.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_source_manifest_is_complete_and_hashed():
    rows = _rows()
    assert len(rows) == 7
    for row in rows:
        assert row["url"].startswith("https://")
        assert row["type"] in {"PUBLIC_REGULATORY_REFERENCE", "PUBLIC_REGULATORY_CASE"}
        assert row["download_status"] == "DOWNLOADED"
        assert len(row["original_sha256"]) == 64
        path = CORPUS / row["path"]
        assert path.is_file()
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        assert actual == row["original_sha256"], row["id"]


def test_sha256_manifest_matches_sources():
    stored = json.loads((MANIFEST / "sha256_manifest.json").read_text(encoding="utf-8"))
    for row in _rows():
        assert stored[row["id"]] == row["original_sha256"]


def test_public_case_versus_synthetic_is_separated():
    rows = {r["id"]: r for r in _rows()}
    assert rows["SRC-F"]["type"] == "PUBLIC_REGULATORY_CASE"
    assert rows["SRC-G"]["type"] == "PUBLIC_REGULATORY_CASE"
    companions = CORPUS / "synthetic_companions"
    files = sorted(companions.glob("*.csv"))
    assert len(files) >= 6
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert "Brassica" not in text and "Viatris" not in text
        data_rows = [line for line in text.splitlines()[1:] if line.strip()]
        assert data_rows, path.name
        assert any("SYNTHETIC" in line for line in data_rows), path.name


def test_expected_source_links_preserve_urls():
    links = json.loads((CORPUS / "evaluation" / "expected_source_links.json").read_text(encoding="utf-8"))
    assert len(links) == 7
    for entry in links.values():
        assert entry["url"].startswith("https://")
        assert entry["original_sha256"]


def test_recorded_evaluation_metrics():
    metrics = json.loads((CORPUS / "evaluation" / "evaluation_metrics.json").read_text(encoding="utf-8"))
    assert metrics["documents_ingested"] == 7
    assert metrics["recall_at_5"] == 1.0
    assert metrics["mrr"] == 1.0
    assert metrics["fabrication_violations"] == 0
    for row in metrics["retrieval"]:
        assert row["hit_at_5"] is True
        assert row["rank"] == 1
