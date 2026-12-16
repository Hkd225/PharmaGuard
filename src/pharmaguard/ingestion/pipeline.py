"""Pipeline — master §A ("Document Intelligence").

file → loader (PDF/DOCX/CSV/TXT) → normalize_text → sections → classification
→ chunking → `Document`/`DocumentVersion` records.

Security (master §9.1): uploads restricted by extension + size; original bytes
hashed for deterministic identity; originals preserved; new documents are
DRAFT — authoritative SOPs require human approval (master §8).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from ..domain.enums import DocumentStatus
from ..domain.ids import new_id
from ..domain.models import Document, DocumentVersion
from ..domain.settings import Settings, get_settings
from .chunker import chunk_documents
from .classifier import ClassificationResult, classify_document
from .extraction import extract_sections, file_sha256, normalize_text
from .loaders import IngestionError, Loader, pick_loader
from .versioning import next_version


@dataclass
class IngestionResult:
    document: Document
    classification: ClassificationResult
    chunks: List
    warnings: List[str] = field(default_factory=list)


def validate_upload(path: Path, settings: Settings) -> Path:
    """Security checks (master §9.1): existence, extension allowlist, size cap.

    Only extensions listed in `settings.allowed_upload_types` and within
    `settings.max_upload_size_mb` are accepted; anything else fails closed.
    """
    path = Path(path)
    if not path.exists() or not path.is_file():
        raise IngestionError(f"Upload not found: {path}")
    ext = path.suffix.lower()
    allowed = {t.lower() for t in settings.allowed_upload_types}
    if ext not in allowed:
        raise IngestionError(
            f"File type '{ext or path.name}' not in allowed list {sorted(allowed)}"
        )
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if path.stat().st_size > max_bytes:
        raise IngestionError(
            f"File size {path.stat().st_size} exceeds limit {max_bytes} bytes"
        )
    return path


def ingest_file(
    path: Path,
    settings: Optional[Settings] = None,
    document_id: Optional[str] = None,
    version: Optional[str] = None,
    owner_role: str = "qa_investigator",
) -> IngestionResult:
    """Run the Document Intelligence pipeline (master §A).

    Returns unsaved records; the caller persists via `save_document`.
    """
    settings = settings or get_settings()
    path = validate_upload(Path(path), settings)
    loader: Loader = pick_loader(path.suffix.lower())
    parsed = loader.load(path)
    text = normalize_text(parsed.text)
    sections = extract_sections(text)
    classification = classify_document(path.name, path.suffix.lower(), text[:1000])

    doc_id = document_id or new_id("DOC")
    ver = version or next_version(None)

    chunks = chunk_documents(doc_id, ver, parsed, text, sections)
    dv = DocumentVersion(
        document_id=doc_id,
        version=ver,
        status=DocumentStatus.DRAFT,
        title=path.name,
        doc_type=classification.type,
        source_path=str(path),
        storage_path=str(path),
        sha256=file_sha256(path),
        byte_size=path.stat().st_size,
        page_count=parsed.page_count,
        section_count=len(sections) or parsed.section_count or None,
        extracted_text_path=None,
    )
    doc = Document(
        document_id=doc_id,
        name=path.name,
        title=path.name,
        doc_type=classification.type,
        owner_role=owner_role,
        tags=[],
        versions=[dv],
        status=DocumentStatus.DRAFT,
    )
    return IngestionResult(
        document=doc,
        classification=classification,
        chunks=chunks,
        warnings=list(parsed.warnings),
    )
