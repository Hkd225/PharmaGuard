"""Evidence coverage assessment for NO_DEVIATION decisions.

Absence of a deviation indicator is NOT proof of absence of deviation.
NO_DEVIATION_DETECTED is permitted only when source coverage is explicitly
verifiable from the available evidence.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Sequence

from .common import extract_missing_evidence_markers

_COMPLETE_RE = re.compile(
    r"\b(complete|full\s+(?:period|shift|day|24\s*h)|all\s+records\s+reviewed|"
    r"monitoring\s+complete|coverage\s+verified|full\s+coverage)\b",
    re.IGNORECASE,
)
_PARTIAL_RE = re.compile(
    r"\b(partial|incomplete|coverage\s+period\s+not\s+confirmed|unknown\s+period|no\s+period|"
    r"only\s+one|limited\s+records)\b",
    re.IGNORECASE,
)
_CALIBRATION_INVALID_RE = re.compile(
    r"\b(uncalibrated|calibration\s+(?:expired|failed|overdue)|sensor\s+not\s+validated)\b",
    re.IGNORECASE,
)


@dataclass
class CoverageAssessment:
    adequate: bool
    reasons: List[str] = field(default_factory=list)
    missing: List[str] = field(default_factory=list)


def assess_coverage(
    evidence_quotes: Sequence[str] = (),
    timeline_events: Sequence[Any] = (),
    context_text: str = "",
) -> CoverageAssessment:
    """Decide whether the examined data can support a 'no deviation' claim."""
    text = " ".join(str(q) for q in evidence_quotes if q)
    text += " " + " ".join(
        str(getattr(e, "description", "") or "") for e in timeline_events
    )
    text += " " + (context_text or "")

    missing = sorted(set(extract_missing_evidence_markers(text)))
    reasons: List[str] = []
    if missing:
        reasons.append("Source explicitly reports missing evidence: " + ", ".join(missing))
    if _PARTIAL_RE.search(text):
        reasons.append("Source describes partial or unverified monitoring coverage.")
    if _CALIBRATION_INVALID_RE.search(text):
        reasons.append("Sensor calibration/validity is not confirmed.")
    if _COMPLETE_RE.search(text) and not _PARTIAL_RE.search(text) and not missing:
        reasons.append("Source explicitly verifies complete monitoring coverage.")
        return CoverageAssessment(True, reasons, [])
    if not reasons and timeline_events:
        # Observations exist and no explicit gap/validity problem was reported.
        # Coverage is treated as adequate for the examined records only; this
        # does NOT by itself prove absence of deviation (NO_DEVIATION still
        # requires an explicit in-specification statement and no indicators).
        reasons.append("Observed records available; no explicit coverage gap reported.")
        return CoverageAssessment(True, reasons, [])
    if not reasons:
        reasons.append("No monitoring observations available.")
    return CoverageAssessment(False, reasons, missing or ["Verified monitoring coverage"])
