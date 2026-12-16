"""Evidence sufficiency gate — functional control before RCA/CAPA.

Three mutually exclusive outcomes:
  SUFFICIENT_EVIDENCE     — deviation indicated and supported by traceable evidence
  INSUFFICIENT_EVIDENCE   — missing/conflicting/unrelevant evidence blocks a conclusion
  NO_DEVIATION_DETECTED   — data present, no deviation indicated (distinct from insufficient)

The gate uses explicit signals extracted from source text and timeline facts.
It never invents measurements, limits, or causal claims.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, List, Optional, Sequence

from .common import (
    extract_deviation_indicators,
    extract_explicit_conflict_signals,
    extract_missing_evidence_markers,
)
from .conflict import detect_conflicts, unresolved_conflicts
from .coverage import assess_coverage

import re

_NORMAL_WORDS = re.compile(
    r"\b(within|in\s+spec(?:ification)?|acceptable|no\s+deviation|"
    r"not\s+deviat(?:e|ed|ing)|normal|in\s+range)\b",
    re.IGNORECASE,
)


class SufficiencyDecision(str, Enum):
    SUFFICIENT_EVIDENCE = "SUFFICIENT_EVIDENCE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    NO_DEVIATION_DETECTED = "NO_DEVIATION_DETECTED"


@dataclass
class SufficiencyAssessment:
    decision: SufficiencyDecision
    reasons: List[str] = field(default_factory=list)
    missing_information: List[str] = field(default_factory=list)
    deviation_indicators: List[str] = field(default_factory=list)
    independent_measurements: int = 0

    @property
    def allows_causal_analysis(self) -> bool:
        return self.decision == SufficiencyDecision.SUFFICIENT_EVIDENCE


def _measurement_identity(source_ref: str, event_time: Optional[int], meas: dict) -> str:
    return "|".join([
        source_ref or "",
        str(event_time or ""),
        str(meas.get("entity") or ""),
        str(meas.get("parameter") or ""),
        str(meas.get("value") if meas.get("value") is not None else ""),
        str(meas.get("unit") or ""),
    ])


def assess_sufficiency(
    timeline_events: Sequence[Any],
    evidence_quotes: Sequence[str] = (),
    conflicting_events: Sequence[Any] = (),
    context_text: str = "",
) -> SufficiencyAssessment:
    """Assess whether evidence supports a causal investigation.

    Rules (deterministic, evidence-grounded):
      - Missing-evidence markers or timestamp conflicts -> INSUFFICIENT.
      - Deviation indicators with at least one traceable measurement -> SUFFICIENT.
      - Traceable measurements with no deviation indicator -> NO_DEVIATION_DETECTED.
      - No evidence at all -> INSUFFICIENT.
    """
    quotes = [q for q in evidence_quotes if q and str(q).strip()]
    # Timeline descriptions are derived from retrieved source text; include them
    # so evidence signals are not lost when an agent supplies events only.
    quotes += [
        str(getattr(e, "description", "") or "")
        for e in timeline_events
        if getattr(e, "description", None)
    ]
    indicators: List[str] = []
    missing: List[str] = []
    if context_text:
        # Investigation title/description explains WHY the case was opened;
        # it is an indicator, never a measured fact or proof of causation.
        indicators.extend(extract_deviation_indicators(context_text))
    for quote in quotes:
        indicators.extend(extract_deviation_indicators(str(quote)))
        missing.extend(extract_missing_evidence_markers(str(quote)))
    indicators = sorted(set(indicators))
    missing = sorted(set(missing))

    # Independent measurements only: identical source+time+entity+value is one fact.
    independent: dict = {}
    conflicts = list(conflicting_events) or [
        e for e in timeline_events if getattr(e, "is_conflicting", False)
    ]
    for e in timeline_events:
        if getattr(e, "value", None) is None:
            continue
        meas = {
            "entity": getattr(e, "entity", None),
            "parameter": getattr(e, "parameter", None),
            "value": getattr(e, "value", None),
            "unit": getattr(e, "unit", None),
        }
        identity = _measurement_identity(
            str(getattr(e, "source_ref", "") or ""),
            getattr(e, "event_time", None),
            meas,
        )
        independent.setdefault(identity, (e, meas))

    findings = detect_conflicts(timeline_events, quotes)
    unresolved = unresolved_conflicts(findings)
    coverage = assess_coverage(quotes, timeline_events, context_text)

    missing_info: List[str] = []
    if missing:
        missing_info.append("Explicitly unavailable evidence: " + ", ".join(missing))
    if conflicts or unresolved:
        missing_info.append("Resolve conflicting timestamp/value observations before concluding.")
    if not coverage.adequate:
        missing_info.extend(coverage.missing)
    if not independent:
        missing_info.append("Measured observation with value, unit, entity and timestamp.")

    if missing:
        return SufficiencyAssessment(
            SufficiencyDecision.INSUFFICIENT_EVIDENCE,
            reasons=["Source text explicitly states that required evidence is unavailable."],
            missing_information=missing_info,
            deviation_indicators=indicators,
            independent_measurements=len(independent),
        )
    if not coverage.adequate:
        return SufficiencyAssessment(
            SufficiencyDecision.INSUFFICIENT_EVIDENCE,
            reasons=["Evidence coverage is not verified: " + "; ".join(coverage.reasons)],
            missing_information=missing_info,
            deviation_indicators=indicators,
            independent_measurements=len(independent),
        )
    explicit_conflicts = extract_explicit_conflict_signals(" ".join(quotes))
    if explicit_conflicts and not any(f.resolved for f in findings):
        # The source itself says its records disagree. Even if retrieval did not
        # surface both values as paired events, this cannot be "no deviation".
        missing_info.append(
            "Source reports conflicting records (" + ", ".join(explicit_conflicts)
            + "); reconcile them before concluding."
        )
        return SufficiencyAssessment(
            SufficiencyDecision.INSUFFICIENT_EVIDENCE,
            reasons=["Source explicitly reports conflicting or inconsistent records."],
            missing_information=missing_info,
            deviation_indicators=indicators,
            independent_measurements=len(independent),
        )
    if unresolved:
        return SufficiencyAssessment(
            SufficiencyDecision.INSUFFICIENT_EVIDENCE,
            reasons=["Material conflict: " + "; ".join(
                f"{f.entity} at {f.event_time}: values {f.values} from {f.sources}"
                for f in unresolved
            )],
            missing_information=missing_info,
            deviation_indicators=indicators,
            independent_measurements=len(independent),
        )
    if conflicts and not indicators:
        return SufficiencyAssessment(
            SufficiencyDecision.INSUFFICIENT_EVIDENCE,
            reasons=["Conflicting observations exist without an independent deviation indicator."],
            missing_information=missing_info,
            deviation_indicators=indicators,
            independent_measurements=len(independent),
        )
    # Explicit statement that observations are in-specification / nothing is
    # wrong, without any deviation indicator -> NO_DEVIATION_DETECTED.
    explicit_normal = any(
        _NORMAL_WORDS.search(q) for q in quotes if q and str(q).strip()
    ) or bool(_NORMAL_WORDS.search(context_text or ""))
    if explicit_normal and not indicators and not conflicts and coverage.adequate:
        return SufficiencyAssessment(
            SufficiencyDecision.NO_DEVIATION_DETECTED,
            reasons=["Source explicitly reports observations within specification "
                     "with verified coverage, and no deviation indicator was found."],
            missing_information=missing_info,
            deviation_indicators=indicators,
            independent_measurements=len(independent),
        )
    traceable = any(getattr(e, "evidence_ids", None) for e in timeline_events)
    if not indicators and not coverage.adequate:
        # An unconfirmed monitoring period cannot be reported as "no deviation",
        # and it cannot support a causal conclusion either.
        return SufficiencyAssessment(
            SufficiencyDecision.INSUFFICIENT_EVIDENCE,
            reasons=["Evidence coverage is not verified: " + "; ".join(coverage.reasons)],
            missing_information=missing_info,
            deviation_indicators=indicators,
            independent_measurements=len(independent),
        )
    if (indicators and (independent or traceable)) or independent:
        return SufficiencyAssessment(
            SufficiencyDecision.SUFFICIENT_EVIDENCE,
            reasons=[f"{len(independent)} independent measured observation(s)"
                     + (f" and {len(indicators)} explicit deviation indicator(s)."
                        if indicators else " with traceable evidence.")],
            missing_information=missing_info,
            deviation_indicators=indicators,
            independent_measurements=len(independent),
        )
    return SufficiencyAssessment(
        SufficiencyDecision.INSUFFICIENT_EVIDENCE,
        reasons=["No traceable measured observation or deviation indicator available."],
        missing_information=missing_info or ["Relevant source documents or observations."],
        deviation_indicators=indicators,
        independent_measurements=len(independent),
    )
