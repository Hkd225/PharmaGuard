# Project Forensic Audit (maps)

Date: 2026-12-14. Read-only summary of the actual implementation. No code was changed by this audit.

## 1. Current OIDC flow
```
Browser -> React (SSO button when /api/v1/meta.auth_mode == "oidc")
  -> GET /auth/oidc/login            (api/oidc_flow.py: creates state, nonce, PKCE S256)
  -> IdP authorization endpoint     (external; NOT CONFIGURED here)
  -> GET /auth/oidc/callback        (single-use state, code exchange, id_token verify)
      OIDCVerifier (providers/oidc.py): discovery, JWKS + rotation, RS256 allowlist,
        iss/aud/exp/iat/nbf/sub/nonce, tenant check
      external_identities (issuer, subject) -> username, role   [server-authoritative]
  -> Set-Cookie pg_session (HttpOnly, SameSite=Lax) + pg_csrf; redirect /app
Subsequent requests: session cookie (HS256, issuer/exp) -> ActorContext(source="session")
Bearer-token clients: OIDC access token -> ActorContext(source="oidc")
Mutating cookie requests: double-submit CSRF (X-CSRF-Token == pg_csrf) in main.py middleware
```
Reused: existing verifier, RBAC, ownership, approval. Modified: BFF routes, cookie session, external identity table, CSRF guard.

## 2. Current external checkpoint flow
```
audit_events (hash chain, governance/audit_chain.py)
  -> checkpoint.build_payload (canonical JSON, payload_hash, sequence boundary, terminal hash)
  -> CheckpointSigner:
       LocalEd25519Signer (cryptography, key file outside DB)
       AwsKmsEd25519Signer (kms:Sign, MessageType=RAW, ED25519_SHA_512)   [contract-tested fake]
  -> local signature verification
  -> CheckpointArchive:
       LocalTestArchive (contract tests only; NOT external)
       S3ObjectLockArchive (versioning + Object Lock retention)          [contract-tested fake]
  -> readback -> verify signature -> record version/retention
  -> verify_against_chain / verify_sequence (rollback, reorder, duplicate, timestamp)
```
External KMS/S3 destination: NOT CONFIGURED. Infrastructure template: `pharmaguard_external_checkpoint_infra/audit_checkpoint_stack.yaml`; read-only preflight: `preflight_check.py` (prints BLOCKED without AWS access).

## 3. Current measurement-to-timeline flow
```
document text (chunk)
  -> agents/common.extract_timestamps          (ISO timestamps -> epoch, sorted unique)
  -> agents/common.extract_timestamp_measurement_pairs
        per physical line: timestamps in order, measurements in order,
        pair index-wise; extra timestamp -> (epoch, None);
        extra measurement -> (None, measurement)
  -> agents/timeline.py: identity = chunk|epoch|entity|value|unit (dedup),
        TimelineEvent(entity, parameter, value, unit, event_time, evidence_ids)
  -> EvidenceRepository.materialize (EV-*)
  -> sufficiency gate: independent measurements keyed by source|time|entity|param|value|unit
```
Old behavior paired by character proximity across the flattened text (DEF-05). Fixed to structural rows.

## 4. Current defect root cause (DEF-05)
- Root cause: `extract_timestamp_measurement_pairs` used absolute character distance (<=180) over the whole chunk, allowing cross-row borrowing and value reuse.
- Fix: same-line pairing only, no reuse, explicit abstention, preservation of unpaired values.
- Regression: `tests/regression/test_measurement_pairing.py` (25 labelled fixtures + metrics + original defect).

## 5. Existing external evaluation artifacts
- `pharmaguard_external_validation_corpus_v1/` - 7 official public sources, manifest hashes, synthetic companions, evaluation metrics (7/7 retrieval rank 1, 0 fabrication violations).
- `pharmaguard_evaluator_handover/` and `_v2/` - evaluator packages (internal preparation, not independent validation).
- `pharmaguard_independent_validation/` - internal reproducibility review, NOT independent.
- `pharmaguard_external_validation_review/` - stop record: no external evaluator report received.
- `pharmaguard_pilot_validation/` - pilot browser login and restart persistence evidence.

## Gaps and external prerequisites
| Gap | Prerequisite | Status |
|---|---|---|
| Real Entra ID login | tenant, client ID/secret, test users | BLOCKED |
| Real AWS checkpoint | AWS account, KMS key, Object Lock bucket, IAM roles | BLOCKED |
| Human usability | participants | NOT PERFORMED |
| Independent validation | external evaluator | NOT PERFORMED |
| OIDC conformance certification | OpenID Foundation suite | NOT RUN |
