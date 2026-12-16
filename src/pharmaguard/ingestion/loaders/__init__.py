"""Loader package — master §A.

See loader_registry: supported extensions are .pdf, .docx, .csv, .txt.
"""

from .base import FileLoader, IngestionError, Loader, ParsedDocument
from .csv_loader import CsvLoader
from .docx_loader import DocxLoader
from .loader_registry import pick_loader, supported_extensions
from .pdf_loader import PyMuPdfLoader
from .text_loader import TextLoader

__all__ = [
    "CsvLoader",
    "DocxLoader",
    "FileLoader",
    "IngestionError",
    "Loader",
    "ParsedDocument",
    "PyMuPdfLoader",
    "TextLoader",
    "pick_loader",
    "supported_extensions",
]
