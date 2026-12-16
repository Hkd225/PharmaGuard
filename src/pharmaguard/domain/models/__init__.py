"""Domain models — master §6 (typed schemas with stable identifiers).

Every module in the system imports from here; nothing in `models/` imports
from `ingestion/`, `retrieval/`, `agents/`, etc. — the dependency direction
is strictly one-way (master §2.4, §3.2).

All identifiers are stable: entity IDs are human-readable (`new_id`),
evidence/SOP/chunk identity is *derived* (`sha256_of`) per master §2.4.
"""

from .document import Document, DocumentVersion
from .document_chunk import DocumentChunk
from .evidence import Evidence
from .timeline import TimelineEvent
from .historical import HistoricalIncident
from .sop import SOPReference
from .rct import RootCauseHypothesis
from .capa import CAPARecommendation
from .verification import CheckResult, VerificationResult
from .investigation import Investigation
from .report import InvestigationReport
from .human_review import HumanReview
from .audit import AuditEvent
from .batch_equipment import Batch, Equipment
from .deviation import Deviation

__all__ = [
    "AuditEvent",
    "Batch",
    "CAPARecommendation",
    "CheckResult",
    "Deviation",
    "Document",
    "DocumentChunk",
    "DocumentVersion",
    "Equipment",
    "Evidence",
    "HistoricalIncident",
    "HumanReview",
    "Investigation",
    "InvestigationReport",
    "RootCauseHypothesis",
    "SOPReference",
    "TimelineEvent",
    "VerificationResult",
]
