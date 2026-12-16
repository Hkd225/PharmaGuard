"""HybridRetriever — master §B (BM25 + vector, RRF, provenance, filtering).

- `load_from_db(session)` — index all stored chunks (idempotent).
- `retrieve(query, session, ...)` — hybrid search with version/metadata
  filtering, dedup and provenance (master §B).

Master §B note: semantic similarity is used for ranking only — it is never
proof that two statements are factually equivalent.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from ..domain.contracts import RetrievalResult
from ..domain.ids import new_id, sha256_of
from ..domain.settings import Settings, get_settings
from ..storage.sqlite import get_document_chunk, list_document_chunks
from .bm25 import BM25Index
from .embeddings import (
    DeterministicHashEmbeddingBackend,
    build_embedding_backend,
)
from .fusion import reciprocal_rank_fusion
from .vector import VectorIndex


class HybridRetriever:
    """Master §B — hybrid retrieval over stored chunks (provenance everywhere)."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self.bm25_index = BM25Index()
        self.vector_index = VectorIndex()
        self._backend = build_embedding_backend(self.settings)
        self._fallback = (
            DeterministicHashEmbeddingBackend()
            if getattr(self.settings, "fallback_to_deterministic", True)
            else None
        )
        self._used_fallback = False
        # Hash embeddings are NOT semantic; do not give them an equal vote in RRF.
        self._non_semantic_embeddings = isinstance(
            self._backend, DeterministicHashEmbeddingBackend
        )

    def _embed(self, texts: List[str]) -> List[List[float]]:
        try:
            return self._backend.embed(texts)
        except Exception:
            if self._fallback is not None:
                self._used_fallback = True
                return self._fallback.embed(texts)
            raise

    def load_from_db(self, session) -> int:
        """Index all stored chunks (idempotent for PoC). Returns chunk count."""
        chunks = list_document_chunks(session)
        self.bm25_index.add_documents(chunks)
        missing = [c for c in chunks if c.chunk_id not in self.vector_index.chunk_ids]
        if missing:
            vectors = self._embed([c.text for c in missing])
            self.vector_index.add([c.chunk_id for c in missing], vectors)
        return len(chunks)

    def retrieve(
        self,
        query: str,
        session,
        *,
        document_ids: Optional[set] = None,
        document_versions: Optional[set] = None,
        query_id: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[RetrievalResult]:
        """Hybrid search — BM25 + vector + RRF, with version/doc filters.

        Master §B: results carry provenance; version filtering is deterministic.
        """
        self.load_from_db(session)
        limit = limit or self.settings.evidence_limit

        bm25_results = self.bm25_index.retrieve(query, self.settings.bm25_top_k)
        non_semantic = self._non_semantic_embeddings or self._used_fallback
        if non_semantic and bm25_results:
            # Hash embeddings have no semantic ranking value; skip the FAISS
            # query entirely when lexical ranking already has candidates.
            vec_results = []
        else:
            qvec = self._embed([query])[0]
            vec_results = self.vector_index.search(qvec, self.settings.vector_top_k)

        allowed: Optional[set] = None
        if document_ids is not None or document_versions is not None:
            allowed = {
                c.chunk_id
                for c in list_document_chunks(session)
                if (document_ids is None or c.document_id in document_ids)
                and (document_versions is None or c.document_version in document_versions)
            }

        bm25_rank: Dict[str, int] = {cid: i + 1 for i, (cid, _s) in enumerate(bm25_results)}
        # A deterministic hash vector has no semantic meaning; excluding it from
        # fusion prevents random neighbours from displacing lexical matches.
        mode = (getattr(self.settings, "retrieval_mode", "hybrid") or "hybrid").lower()
        if mode == "bm25":
            vec_rank = {}
        elif mode == "semantic":
            bm25_rank = {}
        if self._non_semantic_embeddings or self._used_fallback:
            # Hash vectors have no semantic meaning: let lexical matches lead.
            # Keep them only as a last resort when BM25 yields nothing at all
            # (small corpora make rank-bm25 idf exactly zero).
            vec_rank = (
                {} if bm25_rank
                else {cid: i + 1 for i, (cid, _s) in enumerate(vec_results)}
            )
        else:
            vec_rank = {cid: i + 1 for i, (cid, _s) in enumerate(vec_results)}
        if allowed is not None:
            bm25_rank = {c: r for c, r in bm25_rank.items() if c in allowed}
            vec_rank = {c: r for c, r in vec_rank.items() if c in allowed}

        fused = reciprocal_rank_fusion([bm25_rank, vec_rank], k=self.settings.rrf_k)
        ranked_ids = sorted(fused.keys(), key=lambda cid: (-fused[cid], cid))
        if not ranked_ids and allowed:
            # Safety net: with small corpora, negative-idf BM25 scores can clamp to
            # zero and drop everything; fall back to the allowed set (master §B).
            ranked_ids = sorted(allowed)

        bm25_score = {cid: s for cid, s in bm25_results}
        vec_score = {cid: s for cid, s in vec_results}
        results: List[RetrievalResult] = []
        seen_content: set[str] = set()
        for cid in ranked_ids[:limit]:
            chunk = get_document_chunk(session, cid)
            if chunk is None:
                continue
            identity = "|".join([
                chunk.document_id,
                chunk.document_version,
                sha256_of(chunk.text),
            ])
            if identity in seen_content:
                continue
            seen_content.add(identity)
            results.append(
                RetrievalResult(
                    query_id=query_id or new_id("Q"),
                    document_id=chunk.document_id,
                    document_version=chunk.document_version,
                    chunk_id=cid,
                    text=chunk.text,
                    section=chunk.section,
                    page_number=chunk.page_number,
                    evidence_ids=[],  # evidence IDs are assigned by agents/verification (master §6)
                    bm25_score=bm25_score.get(cid),
                    vector_score=vec_score.get(cid),
                    rrf_score=fused.get(cid),
                    retrieval_mode="rrf",
                    valid=True,
                )
            )
        return results
