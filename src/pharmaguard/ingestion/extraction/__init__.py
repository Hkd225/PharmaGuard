"""Extraction — master §A ("Text normalization", "Section detection", "Document integrity").

- `normalize_text` / `extract_sections` / `SectionInfo` — text normalization
  and heuristic section detection.
- `file_sha256` — deterministic hash of original file bytes (master §2.4).
"""

from .integrity import file_sha256
from .normalizer import SectionInfo, extract_sections, normalize_text

__all__ = [
    "SectionInfo",
    "extract_sections",
    "file_sha256",
    "normalize_text",
]
