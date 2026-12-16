"""Plain text loader — master §A (UTF-8; errors → replace, never crash)."""

from pathlib import Path

from .base import FileLoader, IngestionError, ParsedDocument


class TextLoader(FileLoader):
    extension = ".txt"

    def load(self, path: Path) -> ParsedDocument:
        path = self._check_readable(path)
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise IngestionError(f"Cannot read text '{path.name}': {exc}") from exc
        return ParsedDocument(
            name=path.name,
            text=text,
            extension=self.extension,
            byte_size=path.stat().st_size,
            source_path=str(path),
        )
