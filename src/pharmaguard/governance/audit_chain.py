"""Tamper-evident audit hash chain."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Tuple

GENESIS_HASH = "0" * 64


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)


def event_payload(e: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "event_id": e["event_id"],
        "timestamp": e["timestamp"],
        "actor_id": e["actor_id"],
        "actor_type": e["actor_type"],
        "actor_role": e.get("actor_role"),
        "action": e["action"],
        "entity_type": e["entity_type"],
        "entity_id": e["entity_id"],
        "event_type": e["event_type"],
        "previous_state": e.get("previous_state"),
        "new_state": e.get("new_state"),
        "details": e.get("details") or {},
        "output_hash": e.get("output_hash"),
    }


def compute_event_hash(payload: Dict[str, Any], previous_hash: str) -> str:
    return hashlib.sha256(
        (canonical(payload) + "|" + (previous_hash or GENESIS_HASH)).encode("utf-8")
    ).hexdigest()


def verify_chain(events: List[Dict[str, Any]]) -> Tuple[bool, List[str]]:
    issues: List[str] = []
    prev = GENESIS_HASH
    for i, e in enumerate(events):
        if e.get("previous_hash") != prev:
            issues.append(f"reorder/missing at index {i}: previous_hash mismatch ({e.get('event_id')})")
        expected = compute_event_hash(event_payload(e), prev)
        if e.get("event_hash") != expected:
            issues.append(f"tampered event at index {i}: event_hash mismatch ({e.get('event_id')})")
        prev = e.get("event_hash") or expected
    return (not issues), issues
