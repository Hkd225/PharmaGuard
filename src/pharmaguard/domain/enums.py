"""Domain enums — master §6.

Every enum is ``str``-backed so persisted values are readable and stable
across versions. Closed sets use ``Enum``; the few wire-format strings use
``Literal``. Status enums are referenced by every module — defined here so
the dependency direction (everything → domain) holds.
"""

from __future__ import annotations

from enum import Enum


class Environment(str, Enum):
    """Runtime environment descriptor (master §1/§7)."""

    LOCAL = "local"          # Ollama local, data dir = project dir
    TEST = "test"            # pytest — isolated data dir
    STAGING = "staging"
    PRODUCTION = "production"


class DocumentStatus(str, Enum):
    """Master §6 `Document`.status — approve only via human action."""

    DRAFT = "draft"
    APPROVED = "approved"    # human-approved → eligible as authoritative SOP
    ARCHIVED = "archived"
    REJECTED = "rejected"


class DocumentType(str, Enum):
    """Master §A: document classification."""

    SOP = "sop"
    BATCH_RECORD = "batch_record"
    DEVIATION_REPORT = "deviation_report"
    MAINTENANCE_LOG = "maintenance_log"
    ENVIRONMENTAL_LOG = "environmental_log"
    CAPA_RECORD = "capa_record"
    CHANGE_CONTROL_RECORD = "change_control"
    LAB_RECORD = "lab_record"
    OTHER = "other"


class InvestigationStatus(str, Enum):
    """Master §5 lifecycle + terminal/exception states (§5/§6)."""

    CREATED = "created"
    DOCUMENT_COLLECTION = "document_collection"
    DOCUMENT_PROCESSING = "document_processing"
    RETRIEVAL = "retrieval"
    HISTORICAL_ANALYSIS = "historical_analysis"
    TIMELINE_RECONSTRUCTION = "timeline_reconstruction"
    ROOT_CAUSE_ANALYSIS = "root_cause_analysis"
    EVIDENCE_VERIFICATION = "evidence_verification"
    CAPA_RECOMMENDATION = "capa_recommendation"
    SOP_CONSISTENCY_CHECK = "sop_consistency_check"
    REPORT_GENERATION = "report_generation"
    HUMAN_REVIEW = "human_review"
    # Terminal
    APPROVED = "approved"
    REJECTED = "rejected"
    CLOSED = "closed"
    # Exception
    ABORTED = "aborted"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    VERIFICATION_FAILED = "verification_failed"
    NEEDS_MORE_INFORMATION = "needs_more_information"

    @property
    def is_terminal(self) -> bool:
        return self in _TERMINAL_STATES


_TERMINAL_STATES = frozenset({
    InvestigationStatus.REJECTED,
    InvestigationStatus.CLOSED,
    InvestigationStatus.ABORTED,
    InvestigationStatus.INSUFFICIENT_EVIDENCE,
    InvestigationStatus.VERIFICATION_FAILED,
    InvestigationStatus.NEEDS_MORE_INFORMATION,
})


class EvidenceStatus(str, Enum):
    """Master §6 `Evidence`.verification_status."""

    PENDING = "pending"
    VERIFIED = "verified"
    FAILED = "failed"
    NOT_VERIFIED = "not_verified"


class EvidenceSupport(str, Enum):
    """Citation support classification used by agents (master §B, §12)."""

    SUPPORTING = "supporting"
    CONTRADICTING = "contradicting"
    NEUTRAL = "neutral"


class ExtractionMethod(str, Enum):
    """Master §6 `Evidence`.extraction_method."""

    PDF_TEXT = "pdf_text"
    DOCX_TEXT = "docx_text"
    CSV_CELL = "csv_cell"
    MANUAL_ENTRY = "manual_entry"
    AGENT_EXTRACTION = "agent_extraction"
    OCR = "ocr"


class ConfidenceLevel(str, Enum):
    """Master §6 `RootCauseHypothesis`.confidence_assessment."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INSUFFICIENT = "insufficient"   # evidence missing → hypothesis rejected


class HypothesisStatus(str, Enum):
    """Master §6 `RootCauseHypothesis`.status."""

    CANDIDATE = "candidate"        # proposed by agent (never proof)
    ACCEPTED = "accepted"          # verified — enters the report
    REJECTED = "rejected"          # evidence contradicts
    UNSUPPORTED = "unsupported"    # lack of evidence


class Methodology(str, Enum):
    """Analytical methods permitted (master §4/§5); not proof of causation."""

    FIVE_WHYS = "5_whys"
    FISHBONE_ISHIKAWA = "fishbone_ishikawa"
    FAULT_TREE = "fault_tree"
    PROCESS_DEVIATION = "process_deviation"
    MULTI_METHOD = "multi_method"


class CAPAActionType(str, Enum):
    """Master §F: proposed action types."""

    CONTAINMENT = "containment"
    CORRECTIVE = "corrective"
    PREVENTIVE = "preventive"
    FOLLOW_UP = "follow_up"


class ApprovalStatus(str, Enum):
    """Master §6 `CAPARecommendation`.approval_status — human authority."""

    PROPOSED = "proposed"          # AI proposal — visible but not effective
    APPROVED = "approved"          # human-approved (never set by AI)
    REJECTED = "rejected"
    NOT_APPROVED = "not_approved"


class ApprovalAction(str, Enum):
    """Human decision verbs (master §5/§9)."""

    APPROVE = "approve"
    REJECT = "reject"
    REQUEST_CHANGES = "request_changes"
    DEFER = "defer"


class SOPConsistencyStatus(str, Enum):
    """Master §6/§10 `Agent 6` output."""

    CONSISTENT = "consistent"
    POTENTIAL_CONFLICT = "potential_conflict"
    INSUFFICIENT_INFORMATION = "insufficient_information"


class RoleName(str, Enum):
    """RBAC roles (master §9.1/§10)."""

    QA_INVESTIGATOR = "qa_investigator"
    QA_REVIEWER = "qa_reviewer"
    QA_APPROVER = "qa_approver"
    QA_AUDITOR = "qa_auditor"
    IT_ADMIN = "it_admin"
    SYSTEM = "system"


class ActorType(str, Enum):
    """Master §9.4 — who produced an audit event."""

    HUMAN = "human"
    AGENT = "agent"


class ReportStatus(str, Enum):
    """Master §6 `InvestigationReport`.status."""

    DRAFT = "draft"
    FINAL = "final"
    SUPERSEDED = "superseded"
    REJECTED = "rejected"
