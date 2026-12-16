"""Base loader contracts — master §A (file ingestion, integrity checks).

Loaders are read-only over the file and treat their output as *untrusted
data* (master §9.2). `IngestionError` fails closed — nothing is half-ingested.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional


@dataclass
class ParsedDocument:
    """Text extracted from a file (master §A: extraction, metadata, integrity).

    `source_path` is preserved; `page_count`/`section_count` from the loader.
    """

    name: str
    text: str
    extension: str
    byte_size: int
    source_path: str
    page_count: Optional[int] = None
    section_count: Optional[int] = None
    sha256: str = ""
    warnings: List[str] = field(default_factory=list)
    truncated: bool = False


class IngestionError(Exception):
    """Raised when a document cannot be ingested safely — fails closed."""


class Loader(ABC):
    """Abstract loader — extension-specific extraction (master §A)."""

    extension: str = ""

    @abstractmethod
    def load(self, path: Path) -> ParsedDocument:
        raise NotImplementedError

    def _byte_size(self, path: Path) -> int:
        return path.stat().st_size


class FileLoader(Loader):
    """Convenience base: validation that the file exists and is readable."""

    def _check_readable(self, path: Path) -> Path:
        if not path.exists():
            raise IngestionError(f"File not found: {path}")
        if not path.is_file():
            raise IngestionError(f"Not a file: {path}")
        return path
