"""Real authentication + RBAC regression (token mode)."""
from __future__ import annotations

import time

import pytest

from pharmaguard.api.auth import issue_token, validate_token
from pharmaguard.domain.enums import RoleName

SECRET = "test-secret-not-printed"
ISSUER = "pharmaguard"


def test_issue_and_validate_token():
    token = issue_token({"sub": "qa@x.com", "role": "qa_approver", "exp": time.time() + 3600}, SECRET, ISSUER)
    claims = validate_token(token, SECRET, ISSUER)
    assert claims["role"] == "qa_approver"


def test_missing_signature_rejected():
    token = issue_token({"sub": "x", "role": "qa_approver"}, SECRET, ISSUER)
    bad = token.rsplit(".", 1)[0] + ".deadbeef"
    with pytest.raises(Exception):
        validate_token(bad, SECRET, ISSUER)


def test_expired_token_rejected():
    token = issue_token({"sub": "x", "role": "qa_approver", "exp": time.time() - 10}, SECRET, ISSUER)
    with pytest.raises(Exception):
        validate_token(token, SECRET, ISSUER)


def test_wrong_secret_rejected():
    token = issue_token({"sub": "x", "role": "qa_approver"}, SECRET, ISSUER)
    with pytest.raises(Exception):
        validate_token(token, "wrong-secret", ISSUER)


def test_wrong_issuer_rejected():
    token = issue_token({"sub": "x", "role": "qa_approver"}, SECRET, ISSUER)
    with pytest.raises(Exception):
        validate_token(token, SECRET, "other-issuer")


def test_unknown_role_rejected():
    token = issue_token({"sub": "x", "role": "superuser"}, SECRET, ISSUER)
    with pytest.raises(Exception):
        from pharmaguard.domain.enums import RoleName
        RoleName(validate_token(token, SECRET, ISSUER).get("role") or "x")


def test_malformed_token_rejected():
    with pytest.raises(Exception):
        validate_token("not.a.token", SECRET, ISSUER)
    with pytest.raises(Exception):
        validate_token("", SECRET, ISSUER)


def test_role_name_set():
    assert RoleName.QA_APPROVER.value == "qa_approver"
    assert RoleName.SYSTEM.value == "system"
