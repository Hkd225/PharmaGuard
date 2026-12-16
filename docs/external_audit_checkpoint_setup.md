# External Audit Checkpoint Setup (AWS KMS + S3 Object Lock)

Status: **adapters implemented and contract-tested; real AWS integration NOT CONFIGURED** (no account/credentials here).

## Design
```
audit ledger -> verify chain -> canonical checkpoint (checkpoint.py)
  -> CheckpointSigner (LocalEd25519Signer | AwsKmsEd25519Signer)
  -> verify signature locally
  -> CheckpointArchive (LocalTestArchive | S3ObjectLockArchive)
  -> readback -> verify signature again -> record version + retention
```
The existing checkpoint format is preserved, so historical checkpoints still verify.

## AWS target architecture (reference)
- Separate audit-archive AWS account.
- KMS asymmetric key with `ECC_NIST_EDWARDS25519` / `ED25519_SHA_512`.
  The raw Ed25519 call requires `MessageType=RAW`; do **not** add a second hash.
- Versioned S3 bucket with Object Lock enabled.
- Application role: `kms:Sign` + `kms:GetPublicKey` on one key; `s3:PutObject` + `s3:GetObject` on the prefix only.
- **No** `kms:*`, key deletion, `s3:DeleteObject`, Object Lock bypass, bucket-policy edits, or IAM admin.
- Independent verifier role/account holds only the public key and read access.

## Required steps (manual, needs owner authorization)
1. Create the audit archive account and KMS Ed25519 key; record the ARN.
2. Create a versioned bucket with Object Lock.
3. Grant the narrow role above.
4. Install the extra: `pip install -e .[checkpoint]`.
5. Publish a checkpoint (see `docs/audit_checkpoint.md` for the Python snippet).
6. From the independent verifier, download the object and verify the signature with the public key obtained from a separate trust source.
7. Attempt an unauthorized delete - it must be denied.

## Costs and irreversibility
KMS keys and Object Lock retention can be billable and hard to reverse. **Do not create them without explicit owner authorization.** Start with a temporary test bucket and short Governance retention; enable stricter retention only after the owner approves the period.

## Contract tests (run here)
`tests/regression/test_checkpoint_adapters.py` - **8 passed** with contract fakes:
- KMS call contract: `MessageType=RAW`, `SigningAlgorithm=ED25519_SHA_512`.
- S3 put/head/get roundtrip, retention metadata.
- Upload failure and retention denial surface as errors (not success).
- Tampered readback is detected.
- Duplicate publication is idempotent.

## Live gate (BLOCKED)
Declare `EXTERNAL CHECKPOINT LIVE PASS` only after: real account identity, real KMS ARN, real bucket, Object Lock + versioning, actual upload/readback, independent signature verification, denied unauthorized delete, and cross-account ownership. Fakes are **not** cloud integration evidence.
