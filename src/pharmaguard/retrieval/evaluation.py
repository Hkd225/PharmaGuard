"""Retrieval evaluation — master §B / §12.

`calculate_recall`: fraction of relevant IDs in the top-K retrieved list
(master §12.2). Deterministic definition — not LLM similarity.
"""

from __future__ import annotations

from typing import Iterable, Sequence


def calculate_recall(
    retrieved_ids: Sequence[str], relevant_ids: Sequence[str], k: int
) -> float:
    """Recall@K: |top-k ∩ relevant| / |relevant| (master §12.2)."""
    if k < 1:
        raise ValueError("k must be >= 1")
    relevant = set(relevant_ids)
    if not relevant:
        raise ValueError("relevant_ids must be non-empty (master §12.2)")
    top = set(retrieved_ids[:k])
    if not top:
        return 0.0
    return len(top & relevant) / len(relevant)


def evaluate_retrieval(
    retrieved_ids: Sequence[str], relevant_ids: Sequence[str], ks: Iterable[int]
) -> list:
    """Recall@K for multiple K values — [(k, recall), ...] (master §12.2)."""
    return [(k, calculate_recall(retrieved_ids, relevant_ids, k)) for k in ks]
