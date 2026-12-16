"""CSV loader — master §A (stdlib csv; pandas not required, see pyproject).

Rows are flattened to "cell, cell, …" lines so retrieval/citations operate on
CSV cells as the master's §A requires (`CSV extraction`).
"""

import csv
from pathlib import Path

from .base import FileLoader, IngestionError, ParsedDocument


class CsvLoader(FileLoader):
    extension = ".csv"

    def load(self, path: Path) -> ParsedDocument:
        path = self._check_readable(path)
        try:
            with open(path, "r", encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.reader(fh))
        except OSError as exc:
            raise IngestionError(f"Cannot read CSV '{path.name}': {exc}") from exc
        lines = [", ".join(row) for row in rows if any(c.strip() for c in row)]
        return ParsedDocument(
            name=path.name,
            text="\n".join(lines),
            extension=self.extension,
            byte_size=path.stat().st_size,
            source_path=str(path),
            section_count=len(rows) or None,
        )
