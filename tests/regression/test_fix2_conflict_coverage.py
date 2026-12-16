"""Regression: contextual conflict detection and evidence coverage."""
from __future__ import annotations

from pharmaguard.agents.common import extract_timestamps
from pharmaguard.agents.conflict import detect_conflicts, unresolved_conflicts
from pharmaguard.agents.coverage import assess_coverage
from pharmaguard.agents.sufficiency import SufficiencyDecision, assess_sufficiency
from pharmaguard.domain.models.timeline import TimelineEvent

T = extract_timestamps("2026-11-21 10:05:00")[0]


def ev(value, source, entity="T-101", time=T, unit="C", conflicting=False):
    return TimelineEvent(
        event_id=f"TEV-{source}",
        investigation_id="INV-1",
        description=f"{entity} reported {value} {unit}",
        event_time=time,
        source_ref=source,
        entity=entity,
        parameter="temperature",
        value=value,
        unit=unit,
        is_conflicting=conflicting,
        evidence_ids=[f"EV-{source}"],
    )


def test_genuine_conflict_is_unresolved():
    findings = detect_conflicts([ev(26.1, "CH-A"), ev(29.3, "CH-B")])
    assert unresolved_conflicts(findings)
    decision = assess_sufficiency([ev(26.1, "CH-A"), ev(29.3, "CH-B")]).decision
    assert decision == SufficiencyDecision.INSUFFICIENT_EVIDENCE


def test_different_time_is_not_conflict():
    later = T + 3600
    findings = detect_conflicts([ev(26.1, "CH-A"), ev(29.3, "CH-B", time=later)])
    assert not unresolved_conflicts(findings)


def test_equivalent_units_are_not_conflict():
    # 298.15 K == 25.0 C; 25.0 C vs 25.0 C is corroboration.
    findings = detect_conflicts([ev(25.0, "CH-A", unit="C"), ev(298.15, "CH-B", unit="K")])
    assert not unresolved_conflicts(findings)


def test_duplicate_same_source_is_not_independent():
    findings = detect_conflicts([ev(26.1, "CH-A"), ev(26.1, "CH-A")])
    assert not unresolved_conflicts(findings)


def test_independent_corroboration_is_not_conflict():
    findings = detect_conflicts([ev(26.1, "CH-A"), ev(26.1, "CH-B")])
    assert not unresolved_conflicts(findings)


def test_resolved_conflict_can_proceed():
    findings = detect_conflicts(
        [ev(26.1, "CH-A"), ev(29.3, "CH-B")],
        ["Sensor T-101 reading 29.3 C was superseded by the recalibrated value."],
    )
    assert not unresolved_conflicts(findings)


def test_historical_difference_is_not_current_conflict():
    old = T - 86400
    findings = detect_conflicts([ev(26.1, "CH-A"), ev(21.0, "CH-OLD", time=old)])
    assert not unresolved_conflicts(findings)


def test_complete_monitoring_allows_no_deviation():
    text = ("Sensor T-301 reported 22.0 C within 20-25 C. "
            "Monitoring complete: full 24h period, all records reviewed.")
    assert assess_coverage([text]).adequate
    result = assess_sufficiency([ev(22.0, "CH-A")], [text])
    assert result.decision == SufficiencyDecision.NO_DEVIATION_DETECTED


def test_partial_monitoring_does_not_allow_no_deviation():
    text = ("Sensor T-501 reported 22.4 C within 20-25 C. "
            "Monitoring partial: coverage period not confirmed.")
    assert not assess_coverage([text]).adequate
    result = assess_sufficiency([ev(22.4, "CH-A")], [text])
    assert result.decision == SufficiencyDecision.INSUFFICIENT_EVIDENCE


def test_no_monitoring_data_is_insufficient():
    assert not assess_coverage().adequate
    assert assess_sufficiency([]).decision == SufficiencyDecision.INSUFFICIENT_EVIDENCE


def test_uncalibrated_sensor_is_insufficient():
    text = "Sensor T-101 reported 22.0 C; calibration expired."
    assert not assess_coverage([text]).adequate
    assert assess_sufficiency([ev(22.0, "CH-A")], [text]).decision == (
        SufficiencyDecision.INSUFFICIENT_EVIDENCE
    )


def test_explicit_conflict_language_blocks_even_without_paired_events():
    # Retrieval may surface only one side of the conflict; the source statement
    # itself ("readings disagree") must prevent a no-deviation conclusion.
    text = "Temperature readings disagree for the same timestamp: 26.1 C and 29.3 C."
    result = assess_sufficiency([ev(26.1, "CH-A")], [text])
    assert result.decision == SufficiencyDecision.INSUFFICIENT_EVIDENCE


def test_explicit_conflict_language_resolved_can_proceed():
    text = ("Temperature readings disagreed: 26.1 C and 29.3 C. "
            "Sensor T-101 reading 29.3 C was superseded by the recalibrated value.")
    result = assess_sufficiency([ev(26.1, "CH-A")], [text])
    assert result.decision != SufficiencyDecision.NO_DEVIATION_DETECTED


def test_normal_text_without_conflict_language_unaffected():
    text = "Sensor T-301 reported 22.0 C within 20-25 C. Monitoring complete: full 24h period."
    assert assess_sufficiency([ev(22.0, "CH-A")], [text]).decision == (
        SufficiencyDecision.NO_DEVIATION_DETECTED
    )


def test_deviation_with_complete_evidence_is_sufficient():
    text = ("Deviation observed: T-101 reported 28.4 C at 2026-11-21 10:05:00; "
            "Monitoring complete: full 24h period, all records reviewed.")
    assert assess_sufficiency([ev(28.4, "CH-A")], [text]).decision == (
        SufficiencyDecision.SUFFICIENT_EVIDENCE
    )
