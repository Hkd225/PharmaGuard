"""PDF loader — master §A (pymupdf; OCR adapter interface, Phase 2 baseline).

Text extraction preserves page attribution (`page_count`). OCR (scanned
docs) is deferred to an OCR adapter (master §A) — interface defined here so a
pytesseract backend can be attached later without touching the pipeline.
"""

from pathlib import Path
from typing import List

import fitz

from .base import FileLoader, IngestionError, ParsedDocument


class PyMuPdfLoader(FileLoader):
    """Extract text per page using pymupdf (`fitz`)."""

    extension = ".pdf"

    def load(self, path: Path) -> ParsedDocument:
        path = self._check_readable(path)
        try:
            doc = fitz.open(str(path))
        except Exception as exc:  # malformed PDF
            raise IngestionError(f"Cannot open PDF '{path.name}': {exc}") from exc
        pages: List[str] = []
        with doc:
            for page in doc:
                try:
                    pages.append(page.get_text("text"))
                except Exception as exc:  # corrupt page — fail closed
                    raise IngestionError(
                        f"PDF text extraction failed on '{path.name}': {exc}"
                    ) from exc
            page_count = doc.page_count
        return ParsedDocument(
            name=path.name,
            text="\n".join(pages),
            extension=self.extension,
            byte_size=path.stat().st_size,
            source_path=str(path),
            page_count=page_count or None,
            section_count=page_count or None,
        )
