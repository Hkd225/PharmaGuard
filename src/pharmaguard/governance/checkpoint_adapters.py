"""Pluggable signers and archives for audit checkpoints.

Adapters are thin; the checkpoint format (`checkpoint.py`) is unchanged so
historical checkpoints keep verifying.

AWS adapters are optional (boto3 is not a hard dependency). They are tested
with contract fakes only when no AWS account is available; a real deployment
must pass the live gate documented in `docs/external_audit_checkpoint_setup.md`.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Protocol


class CheckpointSigner(Protocol):
    key_id: str

    def sign(self, payload: bytes) -> bytes: ...

    def public_key_pem(self) -> bytes: ...


class CheckpointArchive(Protocol):
    def put(self, name: str, data: bytes) -> str: ...

    def get(self, name: str) -> bytes: ...

    def head(self, name: str) -> Dict[str, Any]: ...


# ---------------------------------------------------------------------------
# Local adapters (verifiable on this machine)
# ---------------------------------------------------------------------------

@dataclass
class LocalEd25519Signer:
    private_key_path: Path
    key_id: str = "local-ed25519"

    def sign(self, payload: bytes) -> bytes:
        from cryptography.hazmat.primitives import serialization

        key = serialization.load_pem_private_key(Path(self.private_key_path).read_bytes(), password=None)
        return key.sign(payload)

    def public_key_pem(self) -> bytes:
        from cryptography.hazmat.primitives import serialization

        key = serialization.load_pem_private_key(Path(self.private_key_path).read_bytes(), password=None)
        return key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )


class LocalTestArchive:
    """Filesystem archive for contract tests. NOT an external destination."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._versions = 0

    def put(self, name: str, data: bytes) -> str:
        target = self.root / name
        existing = target.read_bytes() if target.is_file() else None
        if existing == data:
            return self.head(name)["version_id"]
        self._versions += 1
        target.write_bytes(data)
        (self.root / f"{name}.meta.json").write_text(
            json.dumps({"version_id": str(self._versions), "retention": None}), encoding="utf-8")
        return str(self._versions)

    def get(self, name: str) -> bytes:
        return (self.root / name).read_bytes()

    def head(self, name: str) -> Dict[str, Any]:
        meta_path = self.root / f"{name}.meta.json"
        if not meta_path.is_file():
            return {"version_id": None, "retention": None}
        return json.loads(meta_path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# AWS adapters (optional; boto3 supplied by the deployment)
# ---------------------------------------------------------------------------

class AwsKmsEd25519Signer:
    """KMS asymmetric Ed25519 signer (MessageType=RAW, ED25519_SHA_512).

    The private key never leaves KMS; the application only needs kms:Sign and
    kms:GetPublicKey on this key.
    """

    def __init__(self, kms_client, key_id: str):
        self._kms = kms_client
        self.key_id = key_id

    def sign(self, payload: bytes) -> bytes:
        response = self._kms.sign(
            KeyId=self.key_id,
            Message=payload,
            MessageType="RAW",
            SigningAlgorithm="ED25519_SHA_512",
        )
        return bytes(response["Signature"])

    def public_key_pem(self) -> bytes:
        from cryptography.hazmat.primitives import serialization

        response = self._kms.get_public_key(KeyId=self.key_id)
        der = bytes(response["PublicKey"])
        key = serialization.load_der_public_key(der)
        return key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )


class S3ObjectLockArchive:
    """Versioned, Object-Locked S3 archive (write + readback + retention check)."""

    def __init__(self, s3_client, bucket: str, prefix: str = "audit-checkpoints/",
                 retention_days: Optional[int] = None, retention_mode: str = "GOVERNANCE"):
        self._s3 = s3_client
        self.bucket = bucket
        self.prefix = prefix
        self.retention_days = retention_days
        self.retention_mode = retention_mode

    def _key(self, name: str) -> str:
        return f"{self.prefix}{name}"

    def put(self, name: str, data: bytes) -> str:
        params: Dict[str, Any] = {
            "Bucket": self.bucket,
            "Key": self._key(name),
            "Body": data,
            "ChecksumAlgorithm": "SHA256",
        }
        if self.retention_days:
            import datetime

            params["ObjectLockMode"] = self.retention_mode
            params["ObjectLockRetainUntilDate"] = (
                datetime.datetime.now(datetime.timezone.utc)
                + datetime.timedelta(days=self.retention_days)
            )
        response = self._s3.put_object(**params)
        return str(response.get("VersionId", ""))

    def get(self, name: str) -> bytes:
        response = self._s3.get_object(Bucket=self.bucket, Key=self._key(name))
        return response["Body"].read()

    def head(self, name: str) -> Dict[str, Any]:
        response = self._s3.head_object(Bucket=self.bucket, Key=self._key(name))
        return {
            "version_id": response.get("VersionId"),
            "retention_mode": response.get("ObjectLockMode"),
            "retention_until": str(response.get("ObjectLockRetainUntilDate") or ""),
        }


# ---------------------------------------------------------------------------
# Publish pipeline (sign -> local verify -> upload -> readback -> verify)
# ---------------------------------------------------------------------------

def publish_checkpoint(
    envelope: Dict[str, Any],
    signer: CheckpointSigner,
    archive: CheckpointArchive,
    object_name: str,
) -> Dict[str, Any]:
    """Publish one checkpoint and only report success after readback verification.

    On failure the caller keeps an explicit pending/failed state; nothing is
    marked externally checkpointed.
    """
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import serialization

    payload = json.dumps(envelope, sort_keys=True, separators=(",", ":")).encode("utf-8")
    signature = signer.sign(payload)
    public_key = serialization.load_pem_public_key(signer.public_key_pem())
    public_key.verify(signature, payload)  # raises InvalidSignature locally

    body = json.dumps({
        "envelope": envelope,
        "signature": signature.hex(),
        "signature_alg": "Ed25519",
        "key_id": signer.key_id,
        "payload_sha256": hashlib.sha256(payload).hexdigest(),
    }, sort_keys=True).encode("utf-8")

    version_id = archive.put(object_name, body)
    stored = archive.get(object_name)
    head = archive.head(object_name)
    stored_doc = json.loads(stored)
    stored_payload = json.dumps(stored_doc["envelope"], sort_keys=True,
                                separators=(",", ":")).encode("utf-8")
    try:
        public_key.verify(bytes.fromhex(stored_doc["signature"]), stored_payload)
        readback_verified = True
    except InvalidSignature:
        readback_verified = False
    if not readback_verified:
        raise RuntimeError("checkpoint readback signature verification failed")
    return {
        "external_version": version_id,
        "readback_verified": readback_verified,
        "retention": head.get("retention_mode"),
        "retention_until": head.get("retention_until"),
        "key_id": signer.key_id,
    }
