"""Detached, signed audit checkpoints.

The audit hash chain alone cannot detect an administrator who rewrites the
whole database. A checkpoint anchors the chain's terminal hash to a signature
made with a key that lives OUTSIDE the application database.

Threat-model limits (stated honestly):
- If the checkpoint is stored next to the database and the same person can
  rewrite both, protection is reduced. A truly independent audit requires an
  externally administered, append-only destination (NOT CONFIGURED here).
- The verifier must trust the public key from a separate trust source.
"""
from __future__ import annotations

import base64
import hashlib
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

FORMAT = "pharmaguard-audit-checkpoint/v1"
GENESIS = "0" * 64


def canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def generate_keypair(private_path: Path, public_path: Path) -> None:
    """Create an Ed25519 keypair (private key kept separate from the database)."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    private_path, public_path = Path(private_path), Path(public_path)
    if private_path.exists() or public_path.exists():
        raise FileExistsError("key files already exist; refusing to overwrite")
    private_path.parent.mkdir(parents=True, exist_ok=True)
    public_path.parent.mkdir(parents=True, exist_ok=True)
    key = Ed25519PrivateKey.generate()
    private_path.write_bytes(key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ))
    public_path.write_bytes(key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ))


def build_payload(
    events: List[Dict[str, Any]],
    *,
    checkpoint_id: str,
    key_id: str,
    source: str,
    previous: Optional[Dict[str, Any]] = None,
    signed_at: Optional[int] = None,
) -> Dict[str, Any]:
    """Canonical checkpoint payload for an ordered audit event list."""
    terminal = events[-1].get("event_hash") if events else GENESIS
    payload = {
        "format": FORMAT,
        "checkpoint_id": checkpoint_id,
        "audit_sequence_boundary": len(events),
        "audit_terminal_hash": terminal or GENESIS,
        "previous_checkpoint_hash": previous.get("payload_hash") if previous else None,
        "key_id": key_id,
        "source": source,
        "signed_at": int(signed_at if signed_at is not None else time.time()),
    }
    payload["payload_hash"] = _sha256(canonical(payload))
    return payload


def sign(payload: Dict[str, Any], private_key_path: Path) -> Dict[str, Any]:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = serialization.load_pem_private_key(Path(private_key_path).read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("checkpoint signing key must be Ed25519")
    signature = key.sign(canonical(payload))
    return {
        **payload,
        "signature_alg": "Ed25519",
        "signature": base64.b64encode(signature).decode("ascii"),
    }


def verify_signature(signed: Dict[str, Any], public_key_path: Path) -> Tuple[bool, List[str]]:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    issues: List[str] = []
    payload = {k: v for k, v in signed.items() if k not in ("signature", "signature_alg")}
    if signed.get("signature_alg") != "Ed25519":
        issues.append("unsupported signature algorithm")
        return False, issues
    if payload.get("payload_hash") != _sha256(canonical(
        {k: v for k, v in payload.items() if k != "payload_hash"}
    )):
        issues.append("payload hash mismatch (checkpoint altered)")
    key = serialization.load_pem_public_key(Path(public_key_path).read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        issues.append("public key is not Ed25519")
        return False, issues
    try:
        key.verify(base64.b64decode(signed.get("signature", "")), canonical(payload))
    except InvalidSignature:
        issues.append("signature invalid")
    return (not issues), issues


def verify_against_chain(
    signed: Dict[str, Any], events: List[Dict[str, Any]]
) -> Tuple[bool, List[str]]:
    """Detect rollback (fewer events) or rewrite (different hash at boundary)."""
    issues: List[str] = []
    boundary = int(signed.get("audit_sequence_boundary", -1))
    if boundary < 0:
        issues.append("invalid sequence boundary")
        return False, issues
    if len(events) < boundary:
        issues.append(
            f"audit rollback detected: local chain has {len(events)} events, checkpoint requires {boundary}"
        )
        return False, issues
    local_terminal = (events[boundary - 1].get("event_hash") if boundary > 0 else GENESIS) or GENESIS
    if local_terminal != signed.get("audit_terminal_hash"):
        issues.append("audit chain rewrite detected: terminal hash differs from checkpoint")
    return (not issues), issues


def verify_sequence(checkpoints: List[Dict[str, Any]]) -> Tuple[bool, List[str]]:
    """Detect reordered, replaced, duplicated or time-travelling checkpoints."""
    issues: List[str] = []
    previous: Optional[Dict[str, Any]] = None
    for i, current in enumerate(checkpoints):
        if previous is None:
            previous = current
            continue
        if int(current.get("audit_sequence_boundary", 0)) <= int(previous.get("audit_sequence_boundary", 0)):
            issues.append(f"checkpoint {i}: sequence not increasing")
        if current.get("previous_checkpoint_hash") != previous.get("payload_hash"):
            issues.append(f"checkpoint {i}: previous reference mismatch (reordered or replaced)")
        if int(current.get("signed_at", 0)) < int(previous.get("signed_at", 0)):
            issues.append(f"checkpoint {i}: timestamp went backwards")
        if current.get("payload_hash") == previous.get("payload_hash"):
            issues.append(f"checkpoint {i}: duplicate checkpoint")
        previous = current
    return (not issues), issues


def append_checkpoint(checkpoint_dir: Path, signed: Dict[str, Any]) -> Path:
    """Append to a checkpoint JSONL file (not an independent destination by itself)."""
    checkpoint_dir = Path(checkpoint_dir)
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    path = checkpoint_dir / "audit_checkpoints.jsonl"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(signed, sort_keys=True) + "\n")
    return path


def load_checkpoints(checkpoint_dir: Path) -> List[Dict[str, Any]]:
    path = Path(checkpoint_dir) / "audit_checkpoints.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
