"""Read-only preflight for the external checkpoint trust boundary.

Never creates, modifies, or deletes cloud resources. Exits:
  0 = all checks passed
  1 = a check failed
  3 = BLOCKED (no AWS credentials/SDK in this environment)

Run only after the owner has deployed the stack with explicit authorization.
"""
from __future__ import annotations

import os
import sys


def main() -> int:
    print("PharmaGuard external checkpoint preflight (read-only)")
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError:
        print("BLOCKED: boto3 is not installed (`pip install boto3`). No resources were touched.")
        return 3

    try:
        identity = boto3.client("sts").get_caller_identity()
    except (BotoCoreError, ClientError, Exception) as exc:  # noqa: BLE001 - report type only
        print(f"BLOCKED: no usable AWS credentials ({type(exc).__name__}). No resources were touched.")
        return 3

    print(f"AWS account: {identity.get('Account')}")
    kms_arn = os.environ.get("PHARMAGUARD_CHECKPOINT_KMS_ARN", "")
    bucket = os.environ.get("PHARMAGUARD_CHECKPOINT_BUCKET", "")
    if not kms_arn or not bucket:
        print("FAIL: set PHARMAGUARD_CHECKPOINT_KMS_ARN and PHARMAGUARD_CHECKPOINT_BUCKET.")
        return 1

    failures = []
    kms = boto3.client("kms")
    s3 = boto3.client("s3")
    try:
        key = kms.describe_key(KeyId=kms_arn)["KeyMetadata"]
        print(f"KMS key spec   : {key.get('KeySpec')} usage={key.get('KeyUsage')}")
        if key.get("KeySpec") != "ECC_NIST_EDWARDS25519" or key.get("KeyUsage") != "SIGN_VERIFY":
            failures.append("KMS key is not an Ed25519 SIGN_VERIFY key")
        pub = kms.get_public_key(KeyId=kms_arn)
        print(f"KMS public key : present ({len(pub.get('PublicKey', b''))} bytes)")
    except ClientError as exc:
        failures.append(f"KMS access failed: {exc.response.get('Error', {}).get('Code')}")

    try:
        versioning = s3.get_bucket_versioning(Bucket=bucket).get("Status")
        print(f"S3 versioning  : {versioning}")
        if versioning != "Enabled":
            failures.append("S3 versioning is not enabled")
        lock = s3.get_object_lock_configuration(Bucket=bucket)
        rule = (lock.get("ObjectLockConfiguration") or {}).get("Rule") or {}
        retention = (rule.get("DefaultRetention") or {})
        print(f"Object Lock    : {(lock.get('ObjectLockConfiguration') or {}).get('ObjectLockEnabled')} "
              f"mode={retention.get('Mode')} days={retention.get('Days')}")
        if (lock.get("ObjectLockConfiguration") or {}).get("ObjectLockEnabled") != "Enabled":
            failures.append("Object Lock is not enabled")
    except ClientError as exc:
        failures.append(f"S3 configuration read failed: {exc.response.get('Error', {}).get('Code')}")

    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        return 1
    print("PASS: preflight checks passed. Live publish is still a separate acceptance step.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
