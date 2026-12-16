"""FAISS vector index — master §B.

`faiss-cpu` + `numpy`: `IndexFlatIP` over unit-normalized embeddings
(cosine similarity). Chunk IDs map to positions; persisted via JSON sidecar
+ `faiss.write_index`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import faiss
import numpy as np

from .embeddings import DeterministicHashEmbeddingBackend, EmbeddingBackend


class VectorIndex:
    """Persistent FAISS wrapper; every result carries `chunk_id` (master §B)."""

    def __init__(
        self,
        path: Optional[Path] = None,
        id_map_path: Optional[Path] = None,
        embedding_backend: Optional[EmbeddingBackend] = None,
    ):
        self.path = path
        self.id_map_path = id_map_path
        self._embedding_backend = embedding_backend or DeterministicHashEmbeddingBackend()
        self._id_map: List[str] = []
        self._chunk_to_pos: Dict[str, int] = {}
        self._index: Optional[faiss.Index] = None
        if self.path and self.id_map_path:
            self.load_if_available()

    @property
    def size(self) -> int:
        return self._index.ntotal if self._index is not None else 0

    @property
    def chunk_ids(self) -> List[str]:
        return list(self._chunk_to_pos.keys())

    @staticmethod
    def _normalize(vectors: List[List[float]]) -> np.ndarray:
        arr = np.asarray(vectors, dtype=np.float32)
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return arr / norms

    def add(self, chunk_ids: List[str], vectors: List[List[float]]) -> None:
        """Add vectors; skips chunk IDs already indexed (dedup, master §B)."""
        if not chunk_ids or not vectors:
            return
        new_idx = [i for i, cid in enumerate(chunk_ids) if cid not in self._chunk_to_pos]
        if not new_idx:
            return
        new_vecs = self._normalize([vectors[i] for i in new_idx])
        if self._index is None:
            self._index = faiss.IndexFlatIP(new_vecs.shape[1])
        self._index.add(new_vecs)
        start = self._index.ntotal - len(new_vecs)
        for j, i in enumerate(new_idx):
            cid = chunk_ids[i]
            self._chunk_to_pos[cid] = start + j
            self._id_map.append(cid)

    def search(self, vector: List[float], k: int) -> List[Tuple[str, float]]:
        """Top-k (chunk_id, cosine score) for a query vector (master §B)."""
        if self._index is None or self._index.ntotal == 0 or k <= 0:
            return []
        q = self._normalize([vector])[0]
        n = min(k, self._index.ntotal)
        D, I = self._index.search(q.reshape(1, -1), n)
        return [
            (self._id_map[int(i)], float(D[0][j]))
            for j, i in enumerate(I[0])
            if i >= 0
        ]

    def persist(self) -> None:
        """Write id map (JSON) + FAISS index to disk (master §8)."""
        if not (self.path and self.id_map_path):
            raise ValueError("VectorIndex.path and id_map_path must be set (master §8)")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.id_map_path.parent.mkdir(parents=True, exist_ok=True)
        if self._index is None or self._index.ntotal == 0:
            self.id_map_path.write_text(json.dumps({"id_map": []}), encoding="utf-8")
            return
        faiss.write_index(self._index, str(self.path))
        self.id_map_path.write_text(json.dumps({"id_map": self._id_map}), encoding="utf-8")

    def load_if_available(self) -> bool:
        if (
            self.path and self.id_map_path
            and self.path.exists() and self.id_map_path.exists()
        ):
            self.load()
            return True
        return False

    def load(self) -> None:
        """Load persisted state (id map + FAISS index)."""
        if not (
            self.path and self.id_map_path
            and self.path.exists() and self.id_map_path.exists()
        ):
            raise FileNotFoundError(f"Vector index not found: {self.path}")
        self._index = faiss.read_index(str(self.path))
        data = json.loads(self.id_map_path.read_text(encoding="utf-8"))
        self._id_map = data["id_map"]
        self._chunk_to_pos = {cid: i for i, cid in enumerate(self._id_map)}
