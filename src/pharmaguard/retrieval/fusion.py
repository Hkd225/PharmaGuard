"""Reciprocal Rank Fusion — master §B."""

from __future__ import annotations

from typing import Dict, List


def reciprocal_rank_fusion(rankings: List[Dict[str, int]], k: int = 60) -> Dict[str, float]:
    """Fuse per-index rankings (master §B).

    Each ranking maps `{item_id: rank}` with rank 1 = best. Fused score:
    sum over rankings of `1 / (k + rank)`. Items absent from a ranking
    contribute nothing (standard RRF).
    """
    fused: Dict[str, float] = {}
    for ranking in rankings:
        for item_id, rank in ranking.items():
            fused[item_id] = fused.get(item_id, 0.0) + 1.0 / (k + rank)
    return fused
