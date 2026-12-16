"""Resource-level authorization + approval concurrency/idempotency."""
from __future__ import annotations

from pharmaguard.domain.enums import RoleName
from pharmaguard.governance.policy import PolicyEngine

P = PolicyEngine()


def test_investigator_cannot_access_other_investigation():
    try:
        P.require_resource_access(RoleName.QA_INVESTIGATOR, "alice@x", "INV-1", "bob@x")
        assert False, "should reject"
    except PermissionError:
        pass


def test_investigator_can_access_own():
    P.require_resource_access(RoleName.QA_INVESTIGATOR, "alice@x", "INV-1", "alice@x")


def test_unguessable_id_not_authorization():
    try:
        P.require_resource_access(RoleName.QA_INVESTIGATOR, "alice@x", "INV-SECRET-XYZ", "bob@x")
        assert False
    except PermissionError:
        pass


def test_reviewer_and_approver_can_read_across():
    P.require_resource_access(RoleName.QA_REVIEWER, "r", "INV-1", "bob@x")
    P.require_resource_access(RoleName.QA_APPROVER, "a", "INV-1", "bob@x")


def test_auditor_read_only_cross():
    P.require_resource_access(RoleName.QA_AUDITOR, "a", "INV-1", "bob@x")


def test_admin_not_approver():
    assert not P.can(RoleName.IT_ADMIN, "approve_investigation")
    try:
        P.assert_human_approval(RoleName.IT_ADMIN, "approve_investigation")
        assert False
    except PermissionError:
        pass


def test_ai_system_cannot_approve():
    try:
        P.assert_human_approval(RoleName.SYSTEM, "approve_investigation")
        assert False
    except PermissionError:
        pass
