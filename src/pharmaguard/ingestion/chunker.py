"""Chunking — master §A.

`chunk_text_with_offsets` is the deterministic primitive (used for citation
mapping); `chunk_text` wraps it; `chunk_documents` wraps that into
`DocumentChunk` records with derived `text_hash` (master §2.4) and offsets
into the normalized text.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from ..domain.ids import new_id, sha256_of
from ..domain.models import DocumentChunk
from .extraction import SectionInfo

DEFAULT_CHUNK_SIZE = 800
DEFAULT_OVERLAP = 100


def chunk_text_with_offsets(
    text: str, chunk_size: int = DEFAULT_CHUNK_SIZE, overlap: int = DEFAULT_OVERLAP
) -> List[Tuple[int, str]]:
    """Split text into overlapping chunks of at most `chunk_size` chars.

    Word-aware: prefer breaking at the last whitespace inside the window;
    chunks are stripped; the final chunk carries the text tail.
    Deterministic (master §A).
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be a positive int")
    if not 0 <= overlap < chunk_size:
        raise ValueError("overlap must satisfy 0 <= overlap < chunk_size")
    spans: List[Tuple[int, str]] = []
    if not text.strip():
        return spans
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_size, n)
        if end == n:
            spans.append((start, text[start:].strip()))
            break
        window = text[start:end]
        cut = window.rfind(" ")
        if cut <= 0:
            cut = chunk_size
        chunk = window[:cut].strip()
        if chunk:
            spans.append((start, chunk))
        nxt = start + cut - overlap
        if nxt <= start:
            nxt = start + max(cut, 1)
        if nxt >= n:
            break
        start = nxt
    return spans


def chunk_text(
    text: str, chunk_size: int = DEFAULT_CHUNK_SIZE, overlap: int = DEFAULT_OVERLAP
) -> List[str]:
    return [c for _, c in chunk_text_with_offsets(text, chunk_size, overlap)]


def chunk_documents(
    document_id: str,
    version: str,
    parsed,
    text: str,
    sections: Optional[List[SectionInfo]] = None,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_OVERLAP,
) -> List[DocumentChunk]:
    """Build typed chunks for a parsed document (master §A + master §6)."""
    spans = chunk_text_with_offsets(text, chunk_size, overlap)
    chunks: List[DocumentChunk] = []
    for idx, (start, chunk) in enumerate(spans):
        section_title: Optional[str] = None
        for sec in sections or []:
            if sec.start <= start < sec.end:
                section_title = sec.title
                break
        chunks.append(
            DocumentChunk(
                chunk_id=new_id("CH"),
                document_id=document_id,
                document_version=version,
                section=section_title,
                chunk_index=idx,
                text=chunk,
                start_offset=start,
                end_offset=start + len(chunk),
                text_hash=sha256_of(chunk),
            )
        )
    return chunks
