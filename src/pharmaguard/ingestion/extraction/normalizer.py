"""Text normalization — master §A.

- Unicode NFC (stable identity of characters; quote matching later).
- Strip zero-width/bidi control chars (prompt-injection hygiene, master §9.2).
- Collapse whitespace runs to single spaces (tabs, CRLF); unify newlines.
- Section detection — heuristic headings (short title-like lines).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import List, Optional

_ZERO_WIDTH_RE = re.compile(
    "["
    "\u200b\u200c\u200d\u2060\ufeff"  # zero width space/joiners, BOM
    "\u202a\u202b\u202c\u202d\u202e"  # bidi embedding/overrides
    "\u2066\u2067\u2068\u2069"        # bidi isolates
    "]"
)
_NON_NEWLINE_WS_RE = re.compile(r"[^\S\r\n]+")  # whitespace except newlines
_CRLF_RE = re.compile(r"\r\n|\r")
_MULTI_NL_RE = re.compile(r"\n{3,}")


def normalize_text(text: str) -> str:
    """Normalize text: Unicode NFC, strip control chars, collapse whitespace."""
    text = _ZERO_WIDTH_RE.sub("", text)
    text = unicodedata.normalize("NFC", text)
    text = _NON_NEWLINE_WS_RE.sub(" ", text)
    text = _CRLF_RE.sub("\n", text)
    text = _MULTI_NL_RE.sub("\n\n", text)
    return text.strip()


@dataclass(frozen=True)
class SectionInfo:
    """Detected section — heuristic, best-effort (master §A 'section detection').

    `start`/`end` are offsets into the normalized text; `title` is the heading
    line. Heuristics only — humans confirm sections (master §A/§10).
    """

    start: int
    end: int
    title: str
    page_number: Optional[int] = None


def _looks_like_heading(line: str) -> Optional[str]:
    t = line.strip()
    if not 4 <= len(t) <= 60:
        return None
    if not re.fullmatch(r"[A-Z][A-Za-z0-9 &/\-]*", t):
        return None
    return t


def extract_sections(text: str) -> List[SectionInfo]:
    """Detect heading lines; each section spans until the next heading or end."""
    lines = text.split("\n")
    offsets: List[int] = []
    off = 0
    for line in lines:
        offsets.append(off)
        off += len(line) + 1
    sections: List[SectionInfo] = []
    n = len(lines)
    for i, line in enumerate(lines):
        title = _looks_like_heading(line)
        if not title:
            continue
        start = offsets[i]
        end = len(text)
        for j in range(i + 1, n):
            if _looks_like_heading(lines[j]):
                end = offsets[j]
                break
        sections.append(SectionInfo(start=start, end=end, title=title))
    return sections
