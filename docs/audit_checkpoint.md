# Audit Checkpoint (external trust anchor)

The local audit hash chain detects edits, but an administrator who rewrites the whole database can rebuild it. A **detached signed checkpoint** anchors the chain's terminal hash to a key stored **outside** the database.

## Status
- Implementation + local verification: **DONE** (`governance/checkpoint.py`, 14 tests).
- External destination / independent trust anchor: **NOT CONFIGURED**.
- The checkpoint file stored next to the database is **not** an independent protection by itself.

## Format
`pharmaguard-audit-checkpoint/v1` with canonical JSON:
`format, checkpoint_id, audit_sequence_boundary, audit_terminal_hash, previous_checkpoint_hash, key_id, source, signed_at, payload_hash`, plus `signature_alg=Ed25519` and `signature`.

## Operations
```python
from pharmaguard.governance import checkpoint as cp
from pathlib import Path

# 1. One-time key generation (private key OUTSIDE the DB / project data dir).
cp.generate_keypair(Path("D:/checkpoint-keys/audit_ed25519.pem"),
                    Path("D:/checkpoint-keys/audit_ed25519.pub.pem"))

# 2. Create a checkpoint from the ordered audit events.
events = [e.model_dump(mode="json") for e in list_audit_events(session)]
prev = (cp.load_checkpoints(Path("D:/checkpoint-store")) or [None])[-1]
payload = cp.build_payload(events, checkpoint_id="CK-1", key_id="audit-2026",
                           source="pharmaguard", previous=prev)
signed = cp.sign(payload, Path("D:/checkpoint-keys/audit_ed25519.pem"))
cp.append_checkpoint(Path("D:/checkpoint-store"), signed)

# 3. Verify later (public key from a separate trust source).
ok, issues = cp.verify_signature(signed, Path("D:/checkpoint-keys/audit_ed25519.pub.pem"))
ok2, issues2 = cp.verify_against_chain(signed, events)   # rollback/rewrite detection
ok3, issues3 = cp.verify_sequence(cp.load_checkpoints(Path("D:/checkpoint-store")))
```

## Threat model
| Actor | Capability | Control | Remaining exposure |
|---|---|---|---|
| DB admin | rewrite the local chain | signed checkpoint | can delete the checkpoint file if stored locally |
| Backup thief | roll back an old DB | sequence boundary | needs the checkpoint store to be read-only/offline |
| App user | edit audit rows | hash chain + checkpoint | none within the app |

True independence requires the checkpoint store and the public-key trust source to be administered outside the application host. That is an organizational/deployment dependency, not something application code can guarantee.

## Dependencies
Requires the `checkpoint` extra: `pip install -e .[checkpoint]`.
