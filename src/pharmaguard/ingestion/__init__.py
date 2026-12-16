"""Ingestion package — master §A ("Document Intelligence").

Pipeline (master §3.2):
    file → loader (PDF/DOCX/CSV/TXT) → normalize_text → sections →
    classify_document → chunk_documents → Document / DocumentVersion records

Originals are preserved; new records start as DRAFT — authoritative SOPs
require human approval (master §8).
"""

from .chunker import chunk_documents, chunk_text, chunk_text_with_offsets
from .classifier import ClassificationResult, classify_document
from .extraction import SectionInfo, extract_sections, file_sha256, normalize_text
from .loaders import (
    CsvLoader,
    DocxLoader,
    IngestionError,
    Loader,
    ParsedDocument,
    PyMuPdfLoader,
    TextLoader,
    pick_loader,
    supported_extensions,
)
from .pipeline import IngestionResult, ingest_file, validate_upload
from .versioning import latest_version_string, next_version

__all__ = [
    "CsvLoader",
    "ClassificationResult",
    "DocxLoader",
    "IngestionError",
    "IngestionResult",
    "Loader",
    "ParsedDocument",
    "PyMuPdfLoader",
    "SectionInfo",
    "TextLoader",
    "chunk_documents",
    "chunk_text",
    "chunk_text_with_offsets",
    "classify_document",
    "extract_sections",
    "file_sha256",
    "ingest_file",
    "latest_version_string",
    "next_version",
    "normalize_text",
    "pick_loader",
    "supported_extensions",
    "validate_upload",
]
