"""DOCX loader — master §A (python-docx)."""

from pathlib import Path

import docx

from .base import FileLoader, IngestionError, ParsedDocument


class DocxLoader(FileLoader):
    """Extract paragraphs + table rows via python-docx."""

    extension = ".docx"

    def load(self, path: Path) -> ParsedDocument:
        path = self._check_readable(path)
        try:
            d = docx.Document(str(path))
        except Exception as exc:
            raise IngestionError(f"Cannot open DOCX '{path.name}': {exc}") from exc
        paragraphs = [p.text for p in d.paragraphs]
        # Tables appended as pipe-joined rows (best-effort flattening).
        for table in d.tables:
            for row in table.rows:
                cell_text = " | ".join(cell.text.strip() for cell in row.cells)
                paragraphs.append(cell_text)
        text = "\n".join(p for p in paragraphs if p.strip())
        return ParsedDocument(
            name=path.name,
            text=text,
            extension=self.extension,
            byte_size=path.stat().st_size,
            source_path=str(path),
            section_count=len(d.sections) or None,
        )
