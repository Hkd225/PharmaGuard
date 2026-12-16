"""Document classifier — master §A ("Document classification").

Heuristic classification with explicit confidence; authoritative SOPs still
require human approval (master §8). Phase 2: keyword-based heuristics —
Phase 6 verifies classification against SOP retention rules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from ..domain.enums import DocumentType


@dataclass
class ClassificationResult:
    type: DocumentType
    confidence: float            # 0.0 .. 1.0
    method: str = "keyword_heuristic"
    matched_keywords: List[str] = field(default_factory=list)


def classify_document(
    name: str, extension: str, content_sample: str = ""
) -> ClassificationResult:
    """Classify by filename + content heuristics; unmatched → OTHER/0.0."""
    text = f"{name} {extension} {content_sample}".lower()

    def has_any(keywords: List[str]) -> List[str]:
        return [k for k in keywords if k in text]

    candidates = {
        DocumentType.SOP: has_any([
            "sop ", "sop-", "sop_", "sop:", "standard operating procedure",
        ]),
        DocumentType.DEVIATION_REPORT: has_any([
            "deviation report", "deviation_report", "deviation-report",
            "deviation of", "deviation record",
        ]),
        DocumentType.BATCH_RECORD: has_any([
            "batch record", "batch_record", "batch-record",
            "batch manufacturing record",
        ]),
        DocumentType.MAINTENANCE_LOG: has_any([
            "maintenance log", "maintenance_log", "maintenance-log",
        ]),
        DocumentType.ENVIRONMENTAL_LOG: has_any([
            "environmental log", "environmental_log", "environmental-log",
            "monitoring log", "environmental monitoring",
        ]),
        DocumentType.CAPA_RECORD: has_any([
            "capa record", "capa_record", "capa-record", "capa",
            "corrective and preventive action",
        ]),
        DocumentType.CHANGE_CONTROL_RECORD: has_any([
            "change control", "change request", "change control record",
        ]),
    }
    scored = {t: len(kws) for t, kws in candidates.items()}
    best_type = max(scored, key=scored.get)
    best_score = scored[best_type]
    if best_score == 0:
        return ClassificationResult(
            type=DocumentType.OTHER, confidence=0.0, matched_keywords=[]
        )
    confidence = min(1.0, best_score / 2.0)
    return ClassificationResult(
        type=best_type,
        confidence=confidence,
        matched_keywords=candidates[best_type],
    )
