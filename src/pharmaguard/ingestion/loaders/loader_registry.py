"""Loader registry — master §A.

Unknown/unsupported extensions fail closed (`IngestionError`) — there is no
silent pass-through of arbitrary binary content (master §9.1, §A).
"""

from typing import Dict, Type

from .base import IngestionError, Loader
from .csv_loader import CsvLoader
from .docx_loader import DocxLoader
from .pdf_loader import PyMuPdfLoader
from .text_loader import TextLoader

_LOADERS: Dict[str, Loader] = {
    cls().extension: cls()
    for cls in (PyMuPdfLoader, DocxLoader, CsvLoader, TextLoader)
}


def pick_loader(extension: str) -> Loader:
    loader = _LOADERS.get((extension or "").lower())
    if loader is None:
        raise IngestionError(
            f"Unsupported file type '{extension or '(none)'}' — supported: {sorted(_LOADERS)}"
        )
    return loader


def supported_extensions() -> list:
    return sorted(_LOADERS)
