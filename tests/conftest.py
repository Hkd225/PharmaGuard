"""Shared fixtures — master §8 (local-first PoC; isolated test data dir).

Env vars are set BEFORE importing pharmaguard modules: pydantic-settings
reads them when `Settings()` is first constructed, and `get_settings()` is
cached per process.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

TEST_DATA_ROOT = Path(tempfile.gettempdir()) / "pharmaguard_tests"
TEST_DATA_ROOT.mkdir(parents=True, exist_ok=True)
TEST_DATA_DIR = TEST_DATA_ROOT / "data"

os.environ.setdefault("PHARMAGUARD_ENVIRONMENT", "test")
os.environ["PHARMAGUARD_DATA_DIR"] = str(TEST_DATA_DIR)

import pytest


@pytest.fixture(scope="session")
def settings():
    from pharmaguard.domain.settings import get_settings

    return get_settings()


@pytest.fixture()
def db_session():
    from pharmaguard.storage.sqlite import (
        ORMAuditEvent,
        ORMDocument,
        ORMDocumentChunk,
        ORMDocumentVersion,
        ORMHumanReview,
        ORMInvestigation,
        ORMEvidence,
        init_db,
        session_local,
    )

    init_db()
    with session_local() as session:
        # Test isolation (master §8): wipe persisted tables between tests.
        session.query(ORMDocumentChunk).delete()
        session.query(ORMDocumentVersion).delete()
        session.query(ORMDocument).delete()
        session.query(ORMInvestigation).delete()
        session.query(ORMHumanReview).delete()
        session.query(ORMAuditEvent).delete()
        session.query(ORMEvidence).delete()
        session.commit()
        yield session
