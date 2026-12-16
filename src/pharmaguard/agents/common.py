"""Deterministic extraction helpers — master §A (agents, Phase 5).

Regex-based extractors produce evidence-backed facts (timestamps, equipment
and batch references, SOP references) that agents carry as observations.
Deterministic by design; LLM enhancement is not required for facts
(master §7 — valid facts need no LLM).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?")
_EQUIP_RE = re.compile(r"\bEQ-[A-Za-z0-9-]+\b|\bE-\d{2,}\b")
_BATCH_RE = re.compile(r"\bB-[A-Za-z0-9]{1,8}\b|\bB\d{4,}\b")
_PROC_RE = re.compile(r"\bPROC-[A-Za-z0-9-]+\b|\bP-[A-Za-z0-9-]+\b")
_SOP_RE = re.compile(r"\bSOP-[A-Za-z0-9-]+\b|\bSOP[-_ ]?[0-9]{3,}\b")
_KEYWORD_RE = re.compile(r"[A-Za-z]{3,}")


def extract_timestamps(text: str) -> List[int]:
    """Extract ISO timestamps → epoch seconds (UTC); invalid → skipped.

    Used by TimelineReconstructionAgent — timestamps are facts, not guesses
    (master §2.2).
    """
    out: List[int] = []
    for m in _TS_RE.finditer(text):
        raw = m.group(0).replace("T", " ")
        try:
            dt = datetime.fromisoformat(raw)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            out.append(int(dt.timestamp()))
        except ValueError:
            continue
    return sorted(set(out))


def extract_equipment_refs(text: str) -> List[str]:
    """Best-effort equipment references (heuristics — master §A)."""
    return sorted(set(_EQUIP_RE.findall(text)))


def extract_batch_refs(text: str) -> List[str]:
    return sorted(set(_BATCH_RE.findall(text)))


def extract_process_refs(text: str) -> List[str]:
    return sorted(set(_PROC_RE.findall(text)))


def extract_sop_refs(text: str) -> List[str]:
    return sorted(set(_SOP_RE.findall(text)))


def extract_keywords(text: str) -> List[str]:
    """Lowercased word tokens (len ≥ 3) — used for deterministic similarity."""
    return sorted(set(t.lower() for t in _KEYWORD_RE.findall(text)))


def format_epoch(epoch: int) -> str:
    """Human-readable UTC string for timelines."""
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


_TEMP_RE = re.compile(
    r"\b(T-[A-Za-z0-9-]+|EQ-[A-Za-z0-9-]+)\s+reported\s+([-+]?\d+\.?\d*)\s*(°\s*C|C)\b",
    re.IGNORECASE,
)


def extract_measurement(text: str) -> Optional[Dict[str, Any]]:
    """Extract the first structured temperature observation from chunk text.

    Returns ``None`` when no explicit value is present — never invents
    values or timestamps (master §F2: "Never invent missing timestamps or
    measurements").
    """
    m = _TEMP_RE.search(text)
    if m is None:
        return None
    return {
        "entity": m.group(1),
        "parameter": "temperature",
        "value": float(m.group(2)),
        "unit": "C",
    }


def extract_measurements(text: str) -> List[Dict[str, Any]]:
    """All structured measurement observations from chunk text, in text order.

    Deterministic extraction of explicit values only (master §A) — never
    invents values or entities.
    """
    return [
        {
            "entity": m.group(1),
            "parameter": "temperature",
            "value": float(m.group(2)),
            "unit": "C",
        }
        for m in _TEMP_RE.finditer(text)
    ]


# ---- Evidence-sufficiency signals (deterministic, no invented facts) ------
_DEVIATION_WORDS = re.compile(
    r"(?<![A-Za-z0-9])(deviation_report|deviation|excursion|out of spec|out-of-spec|"
    r"exceed(?:s|ed|ing)?|breach|nonconform(?:ance|ing)?|failure|failed|abnormal|"
    r"on hold|alert|penyimpangan)\b",
    re.IGNORECASE,
)
_MISSING_MARKERS = re.compile(
    r"\b(unavailable|missing|not available|not recorded|no record|"
    r"tidak tersedia|tidak tercatat)\b",
    re.IGNORECASE,
)
_LIMIT_RE = re.compile(
    r"(?:limit|specification|spec|acceptable\s+range|batas)[^0-9\-]{0,24}(\d+\.?\d*)\s*(?:°\s*C|C)",
    re.IGNORECASE,
)


def extract_deviation_indicators(text: str) -> List[str]:
    """Explicit deviation signals found in source text (never inferred)."""
    out: List[str] = []
    for m in _DEVIATION_WORDS.finditer(text or ""):
        out.append(m.group(0).lower())
    limits = [float(x) for x in _LIMIT_RE.findall(text or "")]
    if limits:
        limit = max(limits)
        for meas in extract_measurements(text):
            if meas["value"] > limit:
                out.append(f"{meas['entity']} measured {meas['value']} C above stated limit {limit} C")
    return sorted(set(out))


def extract_missing_evidence_markers(text: str) -> List[str]:
    """Explicit statements that required evidence is absent."""
    return sorted({m.group(0).lower() for m in _MISSING_MARKERS.finditer(text or "")})


_EXPLICIT_CONFLICT = re.compile(
    r"\b(disagree\w*|discrepan\w*|inconsisten\w*|conflicting|contradict\w*)\b",
    re.IGNORECASE,
)


def extract_explicit_conflict_signals(text: str) -> List[str]:
    """Source explicitly states that its records disagree/are inconsistent.

    This is a statement from the source, not an inference: it must not be
    silently treated as 'no deviation'.
    """
    return sorted({m.group(0).lower() for m in _EXPLICIT_CONFLICT.finditer(text or "")})


def extract_timestamp_measurement_pairs(text: str) -> List[tuple]:
    """Pair timestamps with measurements using structural rows only.

    Invariants (DEF-05 fix):
    - A timestamp and a measurement are paired only when they occur on the
      same physical line (a structural row), in left-to-right order.
    - A timestamp never borrows a measurement from another line/event, and a
      measurement is never reused for a second timestamp.
    - A timestamp without a same-row measurement is returned with ``None``
      (explicitly ambiguous) instead of a guessed value.
    - A measurement without a same-row timestamp is preserved as
      ``(None, measurement)`` so no source value disappears silently.

    Returns an ordered list of ``(epoch_seconds_or_None, measurement_or_None)``.
    """
    pairs: List[tuple] = []
    for line in (text or "").splitlines():
        ts_epochs: List[int] = []
        for m in _TS_RE.finditer(line):
            raw = m.group(0).replace("T", " ")
            try:
                dt = datetime.fromisoformat(raw)
            except ValueError:
                continue
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            ts_epochs.append(int(dt.timestamp()))
        measurements = [
            {
                "entity": m.group(1),
                "parameter": "temperature",
                "value": float(m.group(2)),
                "unit": "C",
            }
            for m in _TEMP_RE.finditer(line)
        ]
        for i, epoch in enumerate(ts_epochs):
            pairs.append((epoch, measurements[i] if i < len(measurements) else None))
        for extra in measurements[len(ts_epochs):]:
            pairs.append((None, extra))
    return pairs
