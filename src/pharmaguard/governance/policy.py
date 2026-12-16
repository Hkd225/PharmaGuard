"""PolicyEngine — master §9 (RBAC, deterministic).

Permissions are a pure function of role + action (master §2.4) —
never LLM decisions. See `permissions.py` for the canonical matrix.
"""

from __future__ import annotations

from typing import Optional

from pharmaguard.domain.enums import RoleName

from .permissions import (
    ALLOWED_BY_ROLE,
    APPEND_AUDIT_EVENT,
    CAPA_APPROVAL_ACTIONS,
    CAPA_APPROVAL_ROLES,
    HUMAN_APPROVAL_ACTIONS,
    HUMAN_APPROVAL_ROLES,
)


class PolicyEngine:
    """Deterministic RBAC — used by the API layer, agents and humans alike."""

    def can(self, actor_role: RoleName, action: str) -> bool:
        return action in ALLOWED_BY_ROLE.get(actor_role, frozenset())

    def require(self, actor_role: RoleName, action: str, what: str = "") -> None:
        if not self.can(actor_role, action):
            raise PermissionError(
                f"Role '{actor_role.value}' not permitted to '{action}' {what or ''} (master §9.1)"
            )

    def assert_can(self, actor_role: RoleName, action: str, what: str = "") -> None:
        self.require(actor_role, action, what)

    def assert_human_approval(self, actor_role: RoleName, action: str) -> None:
        """Approvals of investigations/CAPAs are human-only (master §5/§6)."""
        if action not in HUMAN_APPROVAL_ACTIONS or actor_role not in HUMAN_APPROVAL_ROLES:
            raise PermissionError(
                f"Approval of '{action}' requires an authorized human (master §5/§6)"
            )

    def require_resource_access(self, actor_role: RoleName, actor_id: str,
                                investigation_id: Optional[str], owner_actor_id: Optional[str]) -> None:
        """Resource-level authorization on top of role RBAC.

        Investigators may only access investigations they own; reviewers,
        approvers, auditors, admins, and system actors may read across cases
        (approval power is still gated separately by assert_human_approval).
        Unguessable IDs are NOT a substitute for authorization.
        """
        privileged = {
            RoleName.QA_REVIEWER, RoleName.QA_APPROVER, RoleName.QA_AUDITOR,
            RoleName.IT_ADMIN, RoleName.SYSTEM,
        }
        if actor_role in privileged:
            return
        if owner_actor_id in (None, ""):
            return  # legacy rows without recorded owner
        if owner_actor_id == actor_id:
            return
        raise PermissionError(
            f"Actor '{actor_id}' is not authorized for investigation "
            f"'{investigation_id}' (resource ownership)"
        )

    def assert_capa_approval(self, actor_role: RoleName) -> None:
        if actor_role not in CAPA_APPROVAL_ROLES:
            raise PermissionError(
                f"Approval of CAPAs requires a qualified human role (master §5/§6): "
                f"allowed={sorted(r.value for r in CAPA_APPROVAL_ROLES)}"
            )
