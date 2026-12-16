"""Retrieval package — master §B (Hybrid Retrieval).

- `BM25Index` (rank-bm25) + `VectorIndex` (FAISS, faiss-cpu).
- `HybridRetriever` — RRF fusion, provenance, version filtering, dedup.
- `EmbeddingBackend` family: Ollama + deterministic demo backend.
- `calculate_recall` / `evaluate_retrieval` — Recall@K (master §12.2).

Master §B: every retrieval result carries provenance; semantic similarity is
used for ranking only — never as proof of factual equivalence.
"""

from .bm25 import BM25Index, tokenize
from .embeddings import (
    DeterministicHashEmbeddingBackend,
    EmbeddingBackend,
    OllamaEmbeddingBackend,
    build_embedding_backend,
)
from .evaluation import calculate_recall, evaluate_retrieval
from .fusion import reciprocal_rank_fusion
from .retriever import HybridRetriever
from .vector import VectorIndex

__all__ = [
    "BM25Index",
    "DeterministicHashEmbeddingBackend",
    "EmbeddingBackend",
    "HybridRetriever",
    "OllamaEmbeddingBackend",
    "VectorIndex",
    "build_embedding_backend",
    "calculate_recall",
    "evaluate_retrieval",
    "reciprocal_rank_fusion",
    "tokenize",
]
