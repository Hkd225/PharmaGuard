# PHARMAGUARD AI - EXTERNAL INTEGRATION & ASSURANCE REPORT

```
Date:        2026-12-14
Repository:  D:\pharmaguard-ai
Baseline:    338 passed (historical) -> re-run after changes: 395 passed / 0 failed / 0 skipped (904.74s)
```

## 1. OIDC
| Item | Result |
|---|---|
| Provider | Microsoft Entra ID (target; **not configured** here) |
| Tenant | NOT CONFIGURED |
| Discovery | IMPLEMENTED - tenant-scoped issuer, `.well-known/openid-configuration`, issuer cross-check; protocol-tested against a local test IdP |
| Live login | **BLOCKED** - no Entra tenant/client credentials in this environment |
| Signature | RS256 via JWKS, algorithm allowlist; tested |
| Issuer | Validated; wrong issuer rejected (tested) |
| Audience | Validated; wrong audience rejected (tested) |
| Nonce | Validated; mismatch and reuse rejected (tested) |
| PKCE | S256; verifier/challenge mismatch rejected (tested) |
| User mapping | `external_identities (issuer, subject)` - explicit admin linking, no email auto-link; `scripts/link_external_identity.py` |
| Role mapping | Server-side from the linked record only; frontend escalation ignored (tested) |
| Negative tests | 12 token tests + 17 BFF flow tests (state replay, code replay, PKCE mismatch, nonce mismatch, unlinked user, disabled user, tenant, expired session, HttpOnly cookie, logout, CSRF missing/wrong, client-secret file) |
| CSRF | Double-submit token (`X-CSRF-Token` = `pg_csrf` cookie) enforced for cookie-authenticated mutations; SameSite=Lax |
| Client secret | Env `SecretStr` or protected file (`PHARMAGUARD_OIDC_CLIENT_SECRET_FILE`); never sent to the browser |
| Logout | Implemented and tested (cookie cleared) |
| External provider status | **NOT CONFIGURED / LIVE TEST BLOCKED** |

## 2. EXTERNAL AUDIT CHECKPOINT
| Item | Result |
|---|---|
| Cloud account boundary | NOT CONFIGURED |
| KMS key | NOT CONFIGURED (adapter contract-tested with a fake KMS client) |
| Algorithm | Ed25519; KMS contract asserted `MessageType=RAW`, `SigningAlgorithm=ED25519_SHA_512` |
| S3 bucket | NOT CONFIGURED |
| Versioning / Object Lock / Retention | Adapter supports them; **not verified live** |
| Upload / Readback | Publish pipeline implemented; tested with a contract-fake archive |
| Independent verification | Public-key verification tested locally |
| Tamper test | Tampered readback detected (tested) |
| Cloud failure behavior | Errors surface; no success is claimed on failure (tested) |
| Infrastructure template | `pharmaguard_external_checkpoint_infra/audit_checkpoint_stack.yaml` (KMS Ed25519 SIGN_VERIFY, versioned Object-Lock bucket, deny-delete policy) - **not deployed** |
| Preflight | `preflight_check.py` ran read-only -> **BLOCKED** (no boto3/credentials), exit 3, no resources touched |
| Status | **PARTIALLY IMPLEMENTED - EXTERNAL TRUST BOUNDARY NOT CONFIGURED** |

## 3. EXTERNAL PUBLIC TEST CORPUS
| Item | Result |
|---|---|
| Source count | 7 |
| Sources | FDA Data Integrity Q&A; 21 CFR 211; MHRA GxP DI; EudraLex Vol 4; ICH Q9(R1); FDA Brassica warning letter; FDA Viatris warning letter |
| Published dates | Recorded per source in `manifest/sources.csv` (warning letters 2024-07-11 and 2024-12-19) |
| Hashes | `manifest/sha256_manifest.json` + per-source extracted-text SHA-256 |
| Download | 7/7 downloaded 2026-12-14 |
| Ingestion | 7 documents ingested into an isolated temp DB |
| Retrieval | **7/7 query hits at rank 1**; Recall@5 = 1.0; MRR = 1.0 |
| Citation | Document/chunk provenance preserved |
| Ground truth | Hand-written query-to-source mapping (no model-generated labels) |
| Public case vs synthetic | Separate layers; companion CSVs labelled SYNTHETIC and never attributed to the letter companies |
| Artifact integrity tests | **5 passed** (`test_external_corpus_artifacts.py`): hashes match files, URL/date/version preserved, no company attribution in companions, recorded metrics |

## 4. MEASUREMENT PAIRING
| Item | Result |
|---|---|
| Original defect | A value could be copied to unrelated timestamps or borrowed from a neighbouring row |
| Root cause | Character-proximity pairing over flattened text in `agents/common.py` |
| Affected files | `src/pharmaguard/agents/common.py`, `agents/timeline.py` |
| Fix | Same-physical-row structural pairing; no borrowing; abstain with `None`; unpaired values preserved |
| Test matrix | 25 hand-labelled adversarial fixtures |
| False pairs | **0** |
| Missed pairs | 0 |
| Ambiguous pairs | > 0 (abstention exercised) |
| Precision | 1.0 |
| Recall | 1.0 |
| Regression | **27 passed** |
| Status | **COMPLETE (internal)** |

## 5. HUMAN USABILITY
```
Participants: 0
Roles:        none
Tasks:        0 / 17
Completion:   NOT MEASURED
Errors:       NOT MEASURED
Feedback:     none
Changes:      none (no findings yet)
Status:       NOT PERFORMED
```
Protocol: `docs/human_usability_protocol.md`. Results: `docs/human_usability_results.md`.

## 6. INDEPENDENT VALIDATION
```
Evaluator:     none
Independence:  N/A
Scope:         handover package ready (docs/independent_validation_handover.md)
Evidence:      internal artifacts only
Tests:         internal only
Findings:      none from an external party
Report:        none
Status:        NOT PERFORMED
```

## 7. REGRESSION
| Area | Result |
|---|---|
| Python full | **395 passed / 0 failed / 0 skipped** (904.74s) |
| React typecheck | PASS |
| Vitest | 5 passed |
| Build | PASS |
| ESLint | PASS - 0 errors, 15 react-refresh warnings |
| Browser | 11 passed + 4 pilot-login passed |
| Security | auth/RBAC/ownership/approval-race tests pass |
| OIDC | 12 token tests + 14 BFF flow tests pass |
| AWS | 8 adapter contract tests (no live cloud) |
| Measurement | 27 tests |

## 8. PRODUCTION DATA SAFETY
```
Demo database:      %LOCALAPPDATA%\PharmaGuardAI\demo\data - preserved (backed up earlier)
Pilot database:     %LOCALAPPDATA%\PharmaGuardAI\pilot\data - preserved
Production database: D:\pharmaguard-ai\data\pharmaguard.db - NO writes (mtime 2026-11-24)
Writes:             only isolated temp validation databases
Integrity:          ok on temp DBs; foreign keys enabled and clean
```

## 9. RESIDUAL LIMITATIONS
```
OIDC:                 verifier + BFF implemented and protocol-tested; real external provider NOT CONFIGURED
External checkpoint:  adapter + local verification implemented; external trust boundary NOT CONFIGURED
Usability:            NOT PERFORMED (no participants)
Independent validation: NOT PERFORMED (no external evaluator)
Measurement:          structural rows only; decimal comma not parsed; no section-level truth for the corpus
Other risks:          R05 grounding recall, R07 semantic scale, R11 privileged DB admin rewrite
```

## FINAL VERDICT
**PARTIALLY COMPLETE**

All internal work that can be completed in this environment is done and tested. External acceptance (real Entra login, real AWS KMS/S3 Object Lock), human usability, and independent validation remain blocked by missing external access or people, and are not claimed complete. PharmaGuard remains a synthetic PoC: **not production-ready and not GMP-compliant**.
