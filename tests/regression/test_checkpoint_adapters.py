"""Checkpoint signer/archive adapters (AWS adapters tested against contract fakes).

Real AWS KMS/S3 integration is BLOCKED without an AWS account; fakes are not
evidence of cloud integration.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from pharmaguard.governance import checkpoint as cp
from pharmaguard.governance.checkpoint_adapters import (
    AwsKmsEd25519Signer,
    LocalEd25519Signer,
    LocalTestArchive,
    S3ObjectLockArchive,
    publish_checkpoint,
)


class FakeKms:
    """Contract fake: signs with a local Ed25519 key to emulate KMS."""

    def __init__(self, private_key_path: Path, key_id: str):
        self.signer = LocalEd25519Signer(private_key_path, key_id)
        self.calls: list[dict] = []

    def sign(self, **kwargs):
        self.calls.append(kwargs)
        return {"Signature": self.signer.sign(kwargs["Message"])}

    def get_public_key(self, KeyId):  # noqa: N803 - mirrors boto3
        from cryptography.hazmat.primitives import serialization
        pem = self.signer.public_key_pem()
        key = serialization.load_pem_public_key(pem)
        der = key.public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        return {"PublicKey": der, "KeyId": KeyId}


class FakeS3:
    def __init__(self):
        self.objects: dict = {}
        self.versions = 0
        self.deny_put = False

    def put_object(self, **kwargs):
        if self.deny_put:
            raise PermissionError("AccessDenied: retention/policy")
        self.versions += 1
        self.objects[kwargs["Key"]] = {
            "body": kwargs["Body"],
            "version": f"v{self.versions}",
            "mode": kwargs.get("ObjectLockMode"),
            "until": kwargs.get("ObjectLockRetainUntilDate"),
        }
        return {"VersionId": f"v{self.versions}"}

    def get_object(self, Bucket, Key):  # noqa: N803
        import io
        return {"Body": io.BytesIO(self.objects[Key]["body"])}

    def head_object(self, Bucket, Key):  # noqa: N803
        obj = self.objects[Key]
        return {"VersionId": obj["version"], "ObjectLockMode": obj["mode"],
                "ObjectLockRetainUntilDate": obj["until"]}


@pytest.fixture()
def keypair(tmp_path):
    private, public = tmp_path / "keys" / "k.pem", tmp_path / "keys" / "k.pub.pem"
    cp.generate_keypair(private, public)
    return private, public


def _envelope() -> dict:
    return {"format": cp.FORMAT, "checkpoint_id": "CK-1", "audit_sequence_boundary": 3,
            "audit_terminal_hash": "a" * 64, "previous_checkpoint_hash": None,
            "key_id": "k1", "source": "pharmaguard", "signed_at": 1000,
            "payload_hash": "b" * 64}


def test_local_publish_and_readback(tmp_path, keypair):
    archive = LocalTestArchive(tmp_path / "archive")
    signer = LocalEd25519Signer(keypair[0], "local-1")
    result = publish_checkpoint(_envelope(), signer, archive, "ck-1.json")
    assert result["readback_verified"] is True
    assert result["key_id"] == "local-1"


def test_duplicate_publication_is_idempotent(tmp_path, keypair):
    archive = LocalTestArchive(tmp_path / "archive")
    signer = LocalEd25519Signer(keypair[0])
    first = publish_checkpoint(_envelope(), signer, archive, "ck-1.json")
    second = publish_checkpoint(_envelope(), signer, archive, "ck-1.json")
    assert first["external_version"] == second["external_version"]


def test_kms_signer_uses_raw_message_and_ed25519(tmp_path, keypair):
    kms = FakeKms(keypair[0], "arn:aws:kms:test:key/abc")
    signer = AwsKmsEd25519Signer(kms, "arn:aws:kms:test:key/abc")
    signature = signer.sign(b"payload")
    assert signature
    call = kms.calls[0]
    assert call["MessageType"] == "RAW"
    assert call["SigningAlgorithm"] == "ED25519_SHA_512"
    assert call["Message"] == b"payload"
    assert b"BEGIN PUBLIC KEY" in signer.public_key_pem()


def test_s3_archive_put_head_get(tmp_path):
    s3 = FakeS3()
    archive = S3ObjectLockArchive(s3, bucket="audit-archive", retention_days=1)
    version = archive.put("ck-1.json", b"data")
    assert version == "v1"
    assert archive.get("ck-1.json") == b"data"
    head = archive.head("ck-1.json")
    assert head["version_id"] == "v1" and head["retention_mode"] == "GOVERNANCE"


def test_s3_publish_roundtrip(tmp_path, keypair):
    s3 = FakeS3()
    archive = S3ObjectLockArchive(s3, bucket="audit-archive")
    result = publish_checkpoint(_envelope(), LocalEd25519Signer(keypair[0]), archive, "ck.json")
    assert result["readback_verified"] is True
    assert result["external_version"] == "v1"


def test_upload_failure_is_not_reported_as_success(tmp_path, keypair):
    s3 = FakeS3()
    s3.deny_put = True
    archive = S3ObjectLockArchive(s3, bucket="audit-archive")
    with pytest.raises(PermissionError):
        publish_checkpoint(_envelope(), LocalEd25519Signer(keypair[0]), archive, "ck.json")


def test_tampered_archive_readback_detected(tmp_path, keypair):
    s3 = FakeS3()
    archive = S3ObjectLockArchive(s3, bucket="audit-archive")
    original_get = archive.get

    def tampered_get(name):
        body = original_get(name)
        return body.replace(b"CK-1", b"CK-9")

    archive.get = tampered_get  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="readback"):
        publish_checkpoint(_envelope(), LocalEd25519Signer(keypair[0]), archive, "ck.json")


def test_retention_denial_surfaces(monkeypatch, keypair):
    s3 = FakeS3()
    archive = S3ObjectLockArchive(s3, bucket="audit-archive", retention_days=30)

    def deny(**kwargs):
        raise PermissionError("ObjectLockConfigurationNotFoundError")

    s3.put_object = deny  # type: ignore[method-assign]
    with pytest.raises(PermissionError):
        archive.put("ck.json", b"x")
