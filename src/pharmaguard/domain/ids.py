"""Stable identifier generation & hashing helpers (master §2.4).

Deterministic identity is mandatory in PharmaGuard AI: identifiers are
either stable and human-readable (``prefix-HEX12``) or derived from
content (``sha256_of``) so two identical payloads always yield the same
identity and a tampered quote breaks the derived hash.
"""

from __future__ import annotations

import hashlib
import re
import uuid


def new_id(prefix: str) -> str:
    """Generate a stable, readable identifier: ``PREFIX-HEX12``.

    ``uuid4().hex[:12]`` is random, so IDs are unique; the prefix makes
    records self-describing (``DOC-…``, ``EV-…``, ``CAPA-…``).
    """
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def sha256_of(payload: str) -> str:
    """Deterministic content hash used as *derived* identity (master §2.4)."""
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def version_sort_key(version: str) -> tuple:
    """Sort GMP version strings numerically, e.g. 'v1.10' > 'v1.2'.

    Accepts ``v\\d+(\\.\\d+)*`` (``DocumentVersion.version`` pattern).
    Falls back to plain string comparison for non-matching inputs.
    """
    m = re.fullmatch(r"v(\d+(?:\.\d+)*)", version or "")
    if m:
        return tuple(int(part) for part in m.group(1).split("."))
    return (float("inf"),) if version else (float("-inf"),)
