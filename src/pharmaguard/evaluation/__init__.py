"""Evaluation package — master §8 (benchmark runner).

`evaluation/metrics.py` — metric definitions (master §12).
`evaluation/dataset.py` — synthetic dataset loader (master §13).
`evaluation/evaluator.py` — EvaluationRunner (master §8, §14-15).
"""

from .dataset import load_synthetic_dataset
from .evaluator import EvaluationRunner
from .metrics import (
    evidence_coverage,
    evidence_identity_correctness,
    evidence_quote_correctness,
    evidence_relevance,
    evidence_support,
    rca_quality,
    workflow_completion_rate,
)

__all__ = [
    "EvaluationRunner",
    "evidence_coverage",
    "evidence_identity_correctness",
    "evidence_quote_correctness",
    "evidence_relevance",
    "evidence_support",
    "load_synthetic_dataset",
    "rca_quality",
    "workflow_completion_rate",
]
