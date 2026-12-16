"""Investigation lifecycle — master §5.

The single source of truth for permitted transitions (master §5/§6).
Deterministic — state changes are Python, never LLM (master §2.4).
"""

from __future__ import annotations

from typing import Dict, Set

from pharmaguard.domain.enums import InvestigationStatus

# Master §5 lifecycle order.
LIFECYCLE_ORDER: tuple = (
    InvestigationStatus.CREATED,
    InvestigationStatus.DOCUMENT_COLLECTION,
    InvestigationStatus.DOCUMENT_PROCESSING,
    InvestigationStatus.RETRIEVAL,
    InvestigationStatus.HISTORICAL_ANALYSIS,
    InvestigationStatus.TIMELINE_RECONSTRUCTION,
    InvestigationStatus.ROOT_CAUSE_ANALYSIS,
    InvestigationStatus.EVIDENCE_VERIFICATION,
    InvestigationStatus.CAPA_RECOMMENDATION,
    InvestigationStatus.SOP_CONSISTENCY_CHECK,
    InvestigationStatus.REPORT_GENERATION,
    InvestigationStatus.HUMAN_REVIEW,
    InvestigationStatus.APPROVED,
    InvestigationStatus.REJECTED,
    InvestigationStatus.CLOSED,
)

ALLOWED_TRANSITIONS: Dict[InvestigationStatus, Set[InvestigationStatus]] = {
    InvestigationStatus.CREATED: {InvestigationStatus.DOCUMENT_COLLECTION},
    InvestigationStatus.DOCUMENT_COLLECTION: {InvestigationStatus.DOCUMENT_PROCESSING},
    InvestigationStatus.DOCUMENT_PROCESSING: {InvestigationStatus.RETRIEVAL},
    InvestigationStatus.RETRIEVAL: {InvestigationStatus.HISTORICAL_ANALYSIS},
    InvestigationStatus.HISTORICAL_ANALYSIS: {InvestigationStatus.TIMELINE_RECONSTRUCTION},
    InvestigationStatus.TIMELINE_RECONSTRUCTION: {InvestigationStatus.ROOT_CAUSE_ANALYSIS},
    InvestigationStatus.ROOT_CAUSE_ANALYSIS: {InvestigationStatus.EVIDENCE_VERIFICATION},
    InvestigationStatus.EVIDENCE_VERIFICATION: {InvestigationStatus.CAPA_RECOMMENDATION},
    InvestigationStatus.CAPA_RECOMMENDATION: {InvestigationStatus.SOP_CONSISTENCY_CHECK},
    InvestigationStatus.SOP_CONSISTENCY_CHECK: {InvestigationStatus.REPORT_GENERATION},
    InvestigationStatus.REPORT_GENERATION: {InvestigationStatus.HUMAN_REVIEW},
    InvestigationStatus.HUMAN_REVIEW: {InvestigationStatus.APPROVED, InvestigationStatus.REJECTED},
    InvestigationStatus.APPROVED: {InvestigationStatus.CLOSED},
    InvestigationStatus.REJECTED: set(),
}

# Master §5 exception states (terminal, not the happy path).
EXCEPTION_STATES: tuple = (
    InvestigationStatus.ABORTED,
    InvestigationStatus.INSUFFICIENT_EVIDENCE,
    InvestigationStatus.VERIFICATION_FAILED,
    InvestigationStatus.NEEDS_MORE_INFORMATION,
)

# Master §5: terminal states — anything from here cannot transition.
TERMINAL_STATES: frozenset = frozenset({
    InvestigationStatus.REJECTED,
    InvestigationStatus.CLOSED,
    InvestigationStatus.ABORTED,
    InvestigationStatus.INSUFFICIENT_EVIDENCE,
    InvestigationStatus.VERIFICATION_FAILED,
    InvestigationStatus.NEEDS_MORE_INFORMATION,
})

# Exception states are reachable from any non-terminal state (master §5).
for _state in list(ALLOWED_TRANSITIONS):
    if _state not in TERMINAL_STATES:
        ALLOWED_TRANSITIONS[_state] |= set(EXCEPTION_STATES)


def permitted_next_states(state: InvestigationStatus) -> Set[InvestigationStatus]:
    """States that may follow `state` (master §5)."""
    return set(ALLOWED_TRANSITIONS.get(state, set()))


def validate_transition(
    from_state: InvestigationStatus, to_state: InvestigationStatus, reason: str = ""
) -> None:
    """Deterministic transition validation (master §5, §2.4). Raises ValueError."""
    if to_state not in ALLOWED_TRANSITIONS.get(from_state, set()):
        raise ValueError(
            f"Invalid investigation transition: {from_state.value} → {to_state.value}"
            + (f" ({reason})" if reason else "")
        )
