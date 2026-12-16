"""Contextual conflict detection for observed measurements.

A conflict is material only when two INDEPENDENT sources report different
values for the SAME entity, parameter, unit and timestamp, and no verified
resolution is present in the evidence text. Different timestamps, equivalent
units, duplicate records and historical observations are not conflicts.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Sequence, Tuple

_RESolved_RE = re.compile(
    r"\b(resolved|superseded|corrected|recalibrated|explained|voided)\b",
    re.IGNORECASE,
)


@dataclass
class ConflictFinding:
    entity: str
    parameter: str
    canonical_unit: str
    event_time: int
    values: List[float] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)
    resolved: bool = False
    reason: str = ""

    @property
    def material(self) -> bool:
        return len(set(round(v, 4) for v in self.values)) > 1 and not self.resolved


def canonical_value(value: float, unit: str | None) -> Tuple[float, str]:
    """Normalize only conversions that are defined and unambiguous."""
    u = (unit or "").strip()
    if u.lower() in ("c", "°c", "degc", "celsius"):
        return float(value), "C"
    if u.lower() in ("k", "kelvin"):
        return float(value) - 273.15, "C"
    return float(value), u or "unknown"


def detect_conflicts(
    timeline_events: Sequence[Any],
    evidence_quotes: Sequence[str] = (),
    tolerance: float = 0.05,
) -> List[ConflictFinding]:
    """Group observations by context; report unresolved disagreements."""
    groups: Dict[Tuple[str, str, str, int], ConflictFinding] = {}
    for e in timeline_events:
        value = getattr(e, "value", None)
        when = getattr(e, "event_time", None)
        if value is None or when is None:
            continue
        canonical, unit = canonical_value(float(value), getattr(e, "unit", None))
        key = (
            str(getattr(e, "entity", "") or ""),
            str(getattr(e, "parameter", "") or ""),
            unit,
            int(when),
        )
        finding = groups.setdefault(
            key,
            ConflictFinding(
                entity=key[0], parameter=key[1], canonical_unit=unit, event_time=key[3]
            ),
        )
        source = str(getattr(e, "source_ref", "") or "")
        if source and source not in finding.sources:
            finding.sources.append(source)
        if not any(abs(canonical - v) <= tolerance for v in finding.values):
            finding.values.append(round(canonical, 4))
        if getattr(e, "is_conflicting", False):
            finding.reason = finding.reason or "timeline agent flagged a conflict"

    quotes = [str(q) for q in evidence_quotes if q]
    for finding in groups.values():
        # D1: resolution must address THIS finding (entity or one of its
        # values) inside a SINGLE source quote. Quotes are never concatenated,
        # so an unrelated sentence cannot fuse with another record's text.
        finding.resolved = statement_resolves(quotes, finding)
        if finding.material and len(finding.sources) < 2:
            finding.reason = finding.reason or "values differ within one source record"
    return [f for f in groups.values() if f.values]


def statement_resolves(quotes: Sequence[str], finding: ConflictFinding) -> bool:
    """True only when one resolution sentence, inside one quote, references
    this specific finding (its entity or one of its conflicting values)."""
    entity_re = None
    if finding.entity:
        # Token boundary: "T-101" must not match "T-1010".
        entity_re = re.compile(
            r"(?<![A-Za-z0-9-])" + re.escape(finding.entity) + r"(?![A-Za-z0-9-])"
        )
    value_res = [
        re.compile(r"(?<![\d.])" + re.escape(str(value)) + r"(?![\d.])")
        for value in finding.values
    ]
    for quote in quotes:
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", quote or ""):
            if not _RESolved_RE.search(sentence):
                continue
            if entity_re is not None and entity_re.search(sentence):
                return True
            if any(rx.search(sentence) for rx in value_res):
                return True
    return False


def has_resolution_statement(text: str) -> bool:
    """True when source text contains a verified resolution statement."""
    return bool(_RESolved_RE.search(text or ""))


def unresolved_conflicts(findings: Sequence[ConflictFinding]) -> List[ConflictFinding]:
    """Unresolved material disagreements block a conclusion.

    D3: source count is NOT a suppression rule - one source can contain
    contradictory records for the same logical measurement (entity,
    parameter, unit, timestamp all equal via the grouping identity).
    """
    return [f for f in findings if f.material]
