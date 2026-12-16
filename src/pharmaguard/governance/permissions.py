"""Action names & role→action matrix — master §9 (RBAC).

Deterministic (master §2.4): permissions are a pure function of
(role, action). Never LLM decisions.
"""

from __future__ import annotations

from typing import Dict, FrozenSet, Set

from pharmaguard.domain.enums import RoleName

# --- Actions (master §2.4, §5, §6, §9) -------------------------------------
CREATE_INVESTIGATION = "create_investigation"
UPLOAD_DOCUMENT = "upload_document"
APPROVE_DOCUMENT_VERSION = "approve_document_version"
RUN_AGENTS = "run_agents"
SAVE_INVESTIGATION = "save_investigation"
SUBMIT_FOR_REVIEW = "submit_for_review"
REQUEST_CHANGES = "request_changes"
TRANSITION_INVESTIGATION = "transition_investigation"
APPROVE_INVESTIGATION = "approve_investigation"
REJECT_INVESTIGATION = "reject_investigation"
CLOSE_INVESTIGATION = "close_investigation"
REVIEW_CAPA = "review_capa"
APPROVE_CAPA = "approve_capa"
READ = "read"
LIST_INVESTIGATIONS = "list_investigations"
EXPORT_REPORT = "export_report"
VIEW_AUDIT_LOG = "view_audit_log"
APPEND_AUDIT_EVENT = "append_audit_event"

ALL_ACTIONS: FrozenSet[str] = frozenset({
    CREATE_INVESTIGATION,
    UPLOAD_DOCUMENT,
    APPROVE_DOCUMENT_VERSION,
    RUN_AGENTS,
    SAVE_INVESTIGATION,
    SUBMIT_FOR_REVIEW,
    REQUEST_CHANGES,
    TRANSITION_INVESTIGATION,
    APPROVE_INVESTIGATION,
    REJECT_INVESTIGATION,
    CLOSE_INVESTIGATION,
    REVIEW_CAPA,
    APPROVE_CAPA,
    READ,
    LIST_INVESTIGATIONS,
    EXPORT_REPORT,
    VIEW_AUDIT_LOG,
    APPEND_AUDIT_EVENT,
})

# --- Role → allowed actions (master §9.1, §2.4) ------------------------------
ALLOWED_BY_ROLE: Dict[RoleName, Set[str]] = {
    # Primary investigative role (master §10).
    RoleName.QA_INVESTIGATOR: {
        CREATE_INVESTIGATION,
        UPLOAD_DOCUMENT,
        RUN_AGENTS,
        SAVE_INVESTIGATION,
        SUBMIT_FOR_REVIEW,
        TRANSITION_INVESTIGATION,
        READ,
        LIST_INVESTIGATIONS,
        EXPORT_REPORT,
    },
    # Qualified reviewer (not approver) (master §10).
    RoleName.QA_REVIEWER: {
        READ,
        LIST_INVESTIGATIONS,
        SUBMIT_FOR_REVIEW,
        REQUEST_CHANGES,
        EXPORT_REPORT,
        VIEW_AUDIT_LOG,
    },
    # Final authority (master §2.5, §5, §6).
    RoleName.QA_APPROVER: {
        APPROVE_INVESTIGATION,
        REJECT_INVESTIGATION,
        CLOSE_INVESTIGATION,
        REVIEW_CAPA,
        APPROVE_CAPA,
        READ,
        LIST_INVESTIGATIONS,
        EXPORT_REPORT,
        VIEW_AUDIT_LOG,
    },
    # Read-only auditor.
    RoleName.QA_AUDITOR: {
        READ,
        LIST_INVESTIGATIONS,
        VIEW_AUDIT_LOG,
        EXPORT_REPORT,
    },
    # IT: document lifecycle; never investigation approvals (master §9).
    RoleName.IT_ADMIN: {
        UPLOAD_DOCUMENT,
        APPROVE_DOCUMENT_VERSION,
        READ,
        LIST_INVESTIGATIONS,
        EXPORT_REPORT,
        VIEW_AUDIT_LOG,
    },
    # Agents: human-gated actions + audit appends + persistence
    # (master §5/§6: approvals are human-only).
    RoleName.SYSTEM: {
        RUN_AGENTS,
        SAVE_INVESTIGATION,
        READ,
        APPEND_AUDIT_EVENT,
    },
}

# --- Human-only approvals (master §2.5, §5, §6, §9) ----------------------------
HUMAN_APPROVAL_ACTIONS: FrozenSet[str] = frozenset({APPROVE_INVESTIGATION, APPROVE_CAPA, REJECT_INVESTIGATION, CLOSE_INVESTIGATION})

HUMAN_APPROVAL_ROLES: FrozenSet[RoleName] = frozenset({RoleName.QA_APPROVER})

CAPA_APPROVAL_ACTIONS: FrozenSet[str] = frozenset({APPROVE_CAPA})
CAPA_APPROVAL_ROLES: FrozenSet[RoleName] = frozenset({RoleName.QA_APPROVER, RoleName.QA_REVIEWER})
