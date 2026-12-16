"""Embedding backends — master §7.

- `OllamaEmbeddingBackend` — local inference via Ollama `/api/embed`
  (`nomic-embed-text` models are available in this environment).
- `DeterministicHashEmbeddingBackend` — deterministic demo backend;
  master §7: "usable in deterministic demo mode without external LLM access".
"""

from __future__ import annotations

import hashlib
import math
import random
from abc import ABC, abstractmethod
from typing import List, Optional

import httpx

from ..domain.settings import Settings, get_settings


class EmbeddingBackend(ABC):
    """Provider-independent embedding interface (master §7)."""

    @abstractmethod
    def embed(self, texts: List[str]) -> List[List[float]]:
        """Embed texts; callers normalize before indexing."""

    @abstractmethod
    def dim(self) -> int:
        """Embedding dimensionality."""


class OllamaEmbeddingBackend(EmbeddingBackend):
    """Local embeddings via Ollama — `POST /api/embed` (master §7)."""

    def __init__(self, settings: Optional[Settings] = None, timeout: float = 30.0):
        self._settings = settings or get_settings()
        self._timeout = timeout
        self._client = httpx.Client(
            base_url=self._settings.llm_base_url, timeout=timeout
        )
        self._dim: Optional[int] = None

    def embed(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        payload = {"model": self._settings.llm_model, "input": texts}
        response = self._client.post("/api/embed", json=payload)
        response.raise_for_status()
        data = response.json()
        embeddings = data.get("embeddings")
        if embeddings is None and "embedding" in data:
            # Legacy single-text endpoint fallback.
            embeddings = [data["embedding"]]
        vectors = [[float(x) for x in e] for e in embeddings]
        if self._dim is None and vectors:
            self._dim = len(vectors[0])
        return vectors

    def dim(self) -> int:
        if self._dim is None:
            raise ValueError("Ollama embedding dim unknown until first embed() call (master §7)")
        return self._dim

    def close(self) -> None:
        self._client.close()


class DeterministicHashEmbeddingBackend(EmbeddingBackend):
    """Deterministic demo backend — no network/LLM (master §7).

    Unit vectors from SHA-256(text) — stable across runs; demo quality only,
    not semantic-retrieval quality (master §8).
    """

    def __init__(self, dim: int = 384):
        self._dim = dim

    def embed(self, texts: List[str]) -> List[List[float]]:
        vectors: List[List[float]] = []
        for text in texts:
            rng = random.Random(hashlib.sha256(text.encode("utf-8")).digest())
            vec = [rng.uniform(-0.5, 0.5) for _ in range(self._dim)]
            norm = math.sqrt(sum(x * x for x in vec)) or 1.0
            vectors.append([x / norm for x in vec])
        return vectors

    def dim(self) -> int:
        return self._dim


def build_embedding_backend(settings: Optional[Settings] = None) -> EmbeddingBackend:
    """Select backend by provider config (master §7)."""
    settings = settings or get_settings()
    if getattr(settings, "llm_provider", None) == "deterministic":
        return DeterministicHashEmbeddingBackend()
    provider = (getattr(settings, "embedding_provider", "") or "").lower()
    if provider == "semantic":
        model = getattr(settings, "embedding_model", "all-MiniLM-L6-v2") or "all-MiniLM-L6-v2"
        return SemanticEmbeddingBackend(model)
    if provider in ("hash", "deterministic_hash"):
        return DeterministicHashEmbeddingBackend()
    return OllamaEmbeddingBackend(settings)


class SemanticEmbeddingBackend(EmbeddingBackend):
    """Real semantic embedding via sentence-transformers (local, no API key).

    Produces true semantic vectors, NOT a deterministic hash. Provider health
    is explicit; raises if the model cannot be loaded.
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2", dimension: int = 384):
        self._model_name = model_name
        self._dim = dimension
        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(model_name)
        except Exception as exc:
            raise RuntimeError("semantic model unavailable: %s" % exc) from exc

    def dim(self) -> int:
        return self._dim

    def embed(self, texts):
        vecs = self._model.encode(list(texts), normalize_embeddings=True, convert_to_numpy=True)
        return [list(map(float, v)) for v in vecs]
