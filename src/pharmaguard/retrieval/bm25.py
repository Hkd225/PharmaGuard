"""BM25 keyword retrieval — master §B.

rank-bm25's `BM25Okapi` over chunk texts. Chunk IDs are mapped to corpus
positions so results carry provenance (`chunk_id`). Zero-score queries
return empty results (master §B).
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from rank_bm25 import BM25Okapi

from ..domain.models import DocumentChunk

_TOKEN_RE = re.compile(r"[A-Za-z0-9']+")


def tokenize(text: str) -> List[str]:
    """Deterministic tokenization: lowercase alphanumeric+apostrophe runs."""
    return [t for t in _TOKEN_RE.findall(text.lower()) if t]


class BM25Index:
    """BM25Okapi index over stored chunks, keyed by `chunk_id` (master §B)."""

    def __init__(self):
        self._docs: Dict[str, str] = {}
        self._ids: List[str] = []
        self._bm25: Optional[BM25Okapi] = None

    @property
    def size(self) -> int:
        return len(self._ids)

    def _rebuild(self) -> None:
        # rank_bm25 expects tokenized corpora (see its README).
        self._ids = list(self._docs.keys())
        self._bm25 = (
            BM25Okapi([tokenize(self._docs[cid]) for cid in self._ids])
            if self._ids
            else None
        )

    def add_documents(self, chunks: List[DocumentChunk]) -> None:
        """Index chunks; skips already-indexed `chunk_id`s (dedup, master §B)."""
        added = False
        for chunk in chunks:
            if chunk.chunk_id in self._docs:
                continue
            self._docs[chunk.chunk_id] = chunk.text
            added = True
        # Rebuilding the BM25 model is O(N); do it only when the corpus changed.
        if added or self._bm25 is None:
            self._rebuild()

    def retrieve(self, query: str, k: int) -> List[Tuple[str, float]]:
        """Top-k (chunk_id, score). Zero-score results excluded (master §B).

        Note: rank_bm25 clamps negative idfs to `epsilon * average_idf`;
        rare query terms (df ≈ 1, N > 1) yield positive scores here.
        """
        if self._bm25 is None or k <= 0:
            return []
        scores = self._bm25.get_scores(tokenize(query))
        order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))[:k]
        return [(self._ids[i], float(scores[i])) for i in order if scores[i] != 0]
