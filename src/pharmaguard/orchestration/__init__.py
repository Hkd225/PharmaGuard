"""Orchestration package — master §3.2/§5 (controlled workflow execution).

`lifecycle.py` — state machine (master §5); `workflow.py` — InvestigationWorkflow.
"""

from .lifecycle import (
    ALLOWED_TRANSITIONS,
    EXCEPTION_STATES,
    LIFECYCLE_ORDER,
    TERMINAL_STATES,
    permitted_next_states,
    validate_transition,
)
from .workflow import InvestigationWorkflow
from .artifacts import persist_capa_recommendations, persist_root_cause_hypotheses, persist_timeline_events

__all__ = [
    "ALLOWED_TRANSITIONS",
    "EXCEPTION_STATES",
    "InvestigationWorkflow",
    "LIFECYCLE_ORDER",
    "TERMINAL_STATES",
    "permitted_next_states",
    "persist_capa_recommendations",
    "persist_root_cause_hypotheses",
    "persist_timeline_events",
    "validate_transition",
]
