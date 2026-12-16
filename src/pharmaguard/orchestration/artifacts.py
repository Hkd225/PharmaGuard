"""Artifact persistence — master §D (orchestration, Phase 7).

Persist agent artifacts to typed storage (master §6): timeline events,
root-cause hypotheses, CAPA recommendations. Investigation state is updated
(`Investigation.timeline_event_ids`, `.hypothesis_ids`, `.capa_ids`).
"""

from __future__ import annotations

from typing import List, Sequence

from sqlalchemy.orm import Session

from pharmaguard.domain.models import CAPARecommendation, Investigation, RootCauseHypothesis, TimelineEvent
from pharmaguard.storage.sqlite import (
    save_capa_recommendation,
    save_investigation,
    save_root_cause_hypothesis,
    save_timeline_event,
)


def persist_timeline_events(
    session: Session,
    investigation: Investigation,
    events: Sequence[TimelineEvent],
) -> List[TimelineEvent]:
    """Save timeline events + link them on the investigation (master §D, §6)."""
    saved = []
    for event in events:
        if event.event_id not in investigation.timeline_event_ids:
            investigation.timeline_event_ids.append(event.event_id)
        save_timeline_event(session, event)
        saved.append(event)
    save_investigation(session, investigation)
    return saved


def persist_root_cause_hypotheses(
    session: Session,
    investigation: Investigation,
    hypotheses: Sequence[RootCauseHypothesis],
) -> List[RootCauseHypothesis]:
    """Save hypotheses + link them on the investigation (master §D, §6)."""
    saved = []
    for hypothesis in hypotheses:
        if hypothesis.hypothesis_id not in investigation.hypothesis_ids:
            investigation.hypothesis_ids.append(hypothesis.hypothesis_id)
        save_root_cause_hypothesis(session, hypothesis)
        saved.append(hypothesis)
    save_investigation(session, investigation)
    return saved


def persist_capa_recommendations(
    session: Session,
    investigation: Investigation,
    recommendations: Sequence[CAPARecommendation],
) -> List[CAPARecommendation]:
    """Save CAPA proposals + link them on the investigation (master §D, §6)."""
    saved = []
    for recommendation in recommendations:
        if recommendation.capa_id not in investigation.capa_ids:
            investigation.capa_ids.append(recommendation.capa_id)
        save_capa_recommendation(session, recommendation)
        saved.append(recommendation)
    save_investigation(session, investigation)
    return saved
