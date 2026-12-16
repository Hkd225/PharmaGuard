"""Regression tests for the 2026-11-27 large-scale E2E fixes.

Covers: functional evidence sufficiency gate, CAPA/report propagation, and
timestamp-measurement association without value duplication.
"""
from __future__ import annotations

from datetime import datetime, timezone

from pharmaguard.agents.capa import CAPARecommendationAgent
from pharmaguard.agents.common import (
    extract_timestamp_measurement_pairs,
    extract_timestamps,
)
from pharmaguard.agents.report import ReportGenerationAgent
from pharmaguard.agents.root_cause import RootCauseAnalysisAgent
from pharmaguard.agents.sufficiency import SufficiencyDecision, assess_sufficiency
from pharmaguard.domain.enums import ReportStatus
from pharmaguard.domain.models.timeline import TimelineEvent
from pharmaguard.domain.settings import Settings

SETTINGS_KW = {"settings": Settings(llm_provider="deterministic")}


def _event(time: int, value=None, description="observation", source="CH-1",
           entity="T-101", conflicting=False):
    return TimelineEvent(
        event_id="TEV-TEST",
        investigation_id="INV-1",
        description=description,
        event_time=time,
        source_ref=source,
        entity=entity if value is not None else None,
        parameter="temperature" if value is not None else None,
        value=value,
        unit="C" if value is not None else None,
        is_conflicting=conflicting,
    )


def _epoch(text: str) -> int:
    return extract_timestamps(text)[0]


# --- Sufficiency gate -------------------------------------------------------

def test_sufficient_when_deviation_indicated_with_measurement():
    text = "Deviation report: T-101 reported 28.4 C at 2026-11-21 10:05:00; limit is 25.0 C."
    t = _epoch(text)
    a = assess_sufficiency([_event(t, 28.4, text)], [text])
    assert a.decision == SufficiencyDecision.SUFFICIENT_EVIDENCE
    assert a.deviation_indicators
    assert a.allows_causal_analysis


def test_no_deviation_does_not_create_hypotheses():
    text = ("Sensor T-301 reported 22.0 C at 2026-11-21 09:00:00; within 20-25 C. "
            "Monitoring complete: full 24h period, all records reviewed.")
    t = _epoch(text)
    out = RootCauseAnalysisAgent(**SETTINGS_KW).run({
        "investigation_id": "INV-1",
        "timeline_events": [_event(t, 22.0, text)],
        "document_observations": [],
    })
    assert out.status == "completed"
    assert out.data["evidence_sufficiency"] == "NO_DEVIATION_DETECTED"
    assert out.data["no_deviation_detected"] is True
    assert out.data["hypotheses"] == []


def test_missing_evidence_is_insufficient_and_blocks_capa():
    text = "Sensor T-402 reported 27.5 C at 2026-11-23 07:30:00; calibration record unavailable."
    t = _epoch(text)
    rca = RootCauseAnalysisAgent(**SETTINGS_KW).run({
        "investigation_id": "INV-1",
        "timeline_events": [_event(t, 27.5, text)],
        "document_observations": [],
    })
    assert rca.data["evidence_sufficiency"] == "INSUFFICIENT_EVIDENCE"
    assert rca.data["insufficient_evidence"] is True
    assert rca.data["hypotheses"] == []
    capa = CAPARecommendationAgent(**SETTINGS_KW).run({
        "investigation_id": "INV-1",
        "hypotheses": [],
        "evidence_sufficiency": rca.data["evidence_sufficiency"],
        "insufficient_evidence": True,
        "missing_information": rca.data["missing_information"],
    })
    assert capa.data["recommendations"] == []
    assert "INSUFFICIENT" in capa.data["note"]


def test_conflicting_evidence_is_insufficient():
    t = _epoch("Event at 2026-11-21 10:05:00")
    a = assess_sufficiency(
        [_event(t, 26.1, "reading A", "CH-A", conflicting=True),
         _event(t, 29.3, "reading B", "CH-B", conflicting=True)],
        ["Temperature readings disagree for the same timestamp."],
    )
    assert a.decision == SufficiencyDecision.INSUFFICIENT_EVIDENCE


def test_duplicate_measurement_is_not_independent_evidence():
    t = _epoch("Deviation at 2026-11-21 10:05:00")
    dup = _event(t, 26.1, "Deviation T-101 reported 26.1 C", "CH-1")
    a = assess_sufficiency([dup, dup.model_copy(deep=True)], [dup.description])
    assert a.independent_measurements == 1


def test_irrelevant_text_does_not_raise_sufficiency():
    t = _epoch("Log at 2026-11-21 10:05:00")
    a = assess_sufficiency(
        [_event(t, None, "administrative note")],
        ["Administrative note unrelated to manufacturing."],
    )
    assert a.decision == SufficiencyDecision.INSUFFICIENT_EVIDENCE


def test_report_states_no_deviation_without_causal_claims():
    text = "Sensor T-301 reported 22.0 C at 2026-11-21 09:00:00; within range."
    t = _epoch(text)
    out = ReportGenerationAgent(**SETTINGS_KW).run({
        "investigation_id": "INV-1",
        "investigation_description": "Routine monitoring",
        "timeline_events": [_event(t, 22.0, text)],
        "hypotheses": [],
        "capa_recommendations": [],
        "evidence_sufficiency": "NO_DEVIATION_DETECTED",
        "no_deviation_detected": True,
    })
    report = out.data["report"]
    assert report["status"] == ReportStatus.DRAFT.value
    assert "NO_DEVIATION_DETECTED" in report["content"]
    assert "## 3. Root Cause Analysis" not in report["content"]
    assert "## 4. CAPA Proposals" not in report["content"]


# --- Timeline measurement association --------------------------------------

def test_one_measurement_is_not_copied_to_unrelated_timestamps():
    text = (
        "Sensor T-101 reported 26.1 C at 2026-11-21 10:05:00. "
        "Later at 2026-11-21 11:00:00 the log was archived. "
        "Final at 2026-11-21 12:00:00 the record was closed."
    )
    pairs = extract_timestamp_measurement_pairs(text)
    assert len(pairs) == 3
    measured = [m for _t, m in pairs if m is not None]
    assert len(measured) == 1
    assert measured[0]["value"] == 26.1


def test_distinct_measurements_with_same_value_are_kept():
    text = (
        "T-101 reported 26.1 C at 2026-11-21 10:05:00. "
        "T-202 reported 26.1 C at 2026-11-21 10:06:00."
    )
    pairs = extract_timestamp_measurement_pairs(text)
    assert len(pairs) == 2
    assert {m["entity"] for _t, m in pairs if m} == {"T-101", "T-202"}


def test_no_measurement_when_text_has_no_explicit_value():
    text = "Observation at 2026-11-21 10:05:00 was recorded without a reading."
    pairs = extract_timestamp_measurement_pairs(text)
    assert pairs and all(m is None for _t, m in pairs)
