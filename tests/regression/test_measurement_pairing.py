"""DEF-05: structural timestamp-measurement pairing (adversarial, hand-labelled).

The expected behavior is defined by the constructed fixture, not by the
implementation: pair only within one physical row; otherwise abstain (None)
instead of borrowing a value from another row/event.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional, Tuple

import pytest

from pharmaguard.agents.common import extract_timestamp_measurement_pairs


def epoch(text: str) -> int:
    dt = datetime.fromisoformat(text)
    return int(dt.replace(tzinfo=dt.tzinfo or timezone.utc).timestamp())


T1 = epoch("2026-11-02 10:05:00")
T2 = epoch("2026-11-02 10:06:00")
T3 = epoch("2026-11-02 10:07:00")

# (name, text, expected [(epoch_or_None, value_or_None)])
CASES: List[Tuple[str, str, List[Tuple[Optional[int], Optional[float]]]]] = [
    ("01 normal same row", "T-101 reported 26.1 C at 2026-11-02 10:05:00", [(T1, 26.1)]),
    ("02 two rows distinct sensors",
     "T-101 reported 26.1 C at 2026-11-02 10:05:00\nT-202 reported 27.2 C at 2026-11-02 10:06:00",
     [(T1, 26.1), (T2, 27.2)]),
    ("03 two sensors identical timestamp",
     "T-101 reported 26.1 C and T-202 reported 27.2 C at 2026-11-02 10:05:00",
     [(T1, 26.1), (None, 27.2)]),
    ("04 two parameters at identical timestamp",
     "T-101 reported 26.1 C at 2026-11-02 10:05:00; pressure 1.2 bar at 2026-11-02 10:06:00",
     [(T1, 26.1), (T2, None)]),
    ("05 missing timestamp", "T-101 reported 26.1 C", [(None, 26.1)]),
    ("06 missing measurement", "Event at 2026-11-02 10:05:00", [(T1, None)]),
    ("07 missing unit", "T-101 reported 26.1 at 2026-11-02 10:05:00", [(T1, None)]),
    ("08 value separated by newline",
     "T-101 reported 26.1 C\nat 2026-11-02 10:05:00", [(None, 26.1), (T1, None)]),
    ("09 wrapped table row",
     "| 2026-11-02 10:05:00 |\n| T-101 reported 26.1 C |", [(T1, None), (None, 26.1)]),
    ("10 multi-page table header repeated",
     "Page 1\n| Time | Sensor | Value |\n| 2026-11-02 10:05:00 | T-101 reported 26.1 C |\n"
     "Page 2\n| Time | Sensor | Value |\n| T-202 reported 27.2 C |",
     [(T1, 26.1), (None, 27.2)]),
    ("11 repeated timestamp same row",
     "2026-11-02 10:05:00 recheck 2026-11-02 10:05:00 T-101 reported 26.1 C",
     [(T1, 26.1), (T1, None)]),
    ("12 unordered rows",
     "T-202 reported 27.2 C at 2026-11-02 10:06:00\nT-101 reported 26.1 C at 2026-11-02 10:05:00",
     [(T2, 27.2), (T1, 26.1)]),
    ("13 multiple decimal values", "T-101 reported 26.15 C at 2026-11-02 10:05:00", [(T1, 26.15)]),
    ("14 decimal comma", "T-101 reported 26,1 C at 2026-11-02 10:05:00", [(T1, None)]),
    ("15 negative measurement", "T-101 reported -5.0 C at 2026-11-02 10:05:00", [(T1, -5.0)]),
    ("16 ambiguous date format", "02/11/2026 10:05 T-101 reported 26.1 C", [(None, 26.1)]),
    ("17 timezone suffix Z (documented: treated as UTC)",
     "T-101 reported 26.1 C at 2026-11-02 10:05:00Z", [(T1, 26.1)]),
    ("18 duplicate measurement same row",
     "T-101 reported 26.1 C at 2026-11-02 10:05:00; T-101 reported 26.1 C at 2026-11-02 10:05:00",
     [(T1, 26.1), (T1, 26.1)]),
    ("19 chunk split across row boundary",
     "T-101 reported 26.1 C at 2026-11-", [(None, 26.1)]),
    ("20 column order reversed", "2026-11-02 10:05:00 | T-101 reported 26.1 C", [(T1, 26.1)]),
    ("21 similar text from another document line",
     "T-101 reported 26.1 C at 2026-11-02 10:05:00\nT-101 reported 26.1 C at 2026-11-02 10:07:00",
     [(T1, 26.1), (T3, 26.1)]),
    ("22 sensor mismatch",
     "T-101 reported 26.1 C at 2026-11-02 10:05:00\nT-202 at 2026-11-02 10:05:00",
     [(T1, 26.1), (T1, None)]),
    ("23 invalid unit", "T-101 reported 26.1 F at 2026-11-02 10:05:00", [(T1, None)]),
    ("24 ambiguous continuation",
     "2026-11-02 10:05:00\nT-101 reported 26.1 C", [(T1, None), (None, 26.1)]),
    ("25 no row metadata (single line, two timestamps one value)",
     "at 2026-11-02 10:05:00 and 2026-11-02 10:06:00 T-101 reported 26.1 C",
     [(T1, 26.1), (T2, None)]),
]


@pytest.mark.parametrize("name,text,expected", CASES, ids=[c[0] for c in CASES])
def test_pairing_fixture(name, text, expected):
    actual = [(t, (m or {}).get("value")) for t, m in extract_timestamp_measurement_pairs(text)]
    assert actual == expected, name


def test_pairing_metrics_on_adversarial_suite():
    true_pairs = false_pairs = missed = ambiguous = 0
    for _name, text, expected in CASES:
        actual = [(t, (m or {}).get("value")) for t, m in extract_timestamp_measurement_pairs(text)]
        expected_pairs = [(t, v) for t, v in expected if t is not None and v is not None]
        actual_pairs = [(t, v) for t, v in actual if t is not None and v is not None]
        ambiguous += sum(1 for t, v in expected if (t is None) != (v is None))
        for pair in actual_pairs:
            if pair in expected_pairs:
                true_pairs += 1
            else:
                false_pairs += 1
        for pair in expected_pairs:
            if pair not in actual_pairs:
                missed += 1
    precision = true_pairs / (true_pairs + false_pairs) if (true_pairs + false_pairs) else None
    recall = true_pairs / (true_pairs + missed) if (true_pairs + missed) else None
    # Hard requirement: no incorrect cross-event association.
    assert false_pairs == 0
    assert precision == 1.0
    assert recall == 1.0
    assert ambiguous > 0  # abstention is exercised, not avoided


def test_original_defect_regression():
    """Original defect: one value copied to unrelated timestamps; later a value
    from the following row could be borrowed. Now: same-row only."""
    text = (
        "Sensor T-101 reported 26.1 C at 2026-11-02 10:05:00. "
        "Later at 2026-11-02 11:00:00 the log was archived."
    )
    values = [m["value"] for _t, m in extract_timestamp_measurement_pairs(text) if m]
    assert values == [26.1]
