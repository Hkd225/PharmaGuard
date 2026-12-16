# Threat model (analysis, not certification)
Asset/actor/surface/scenario/control/residual/severity/recommendation/verification per area.

- **Authentication**: user; login; forged token; invalid sig→401; OIDC NOT IMPLEMENTED. high→medium. Verify tests.
- **Authorization**: investigator; resource; cross-investigation; `require_resource_access`; nested follows parent. NOT bypass; owner NULL handled. medium. tests.
- **Resource ownership**: user; id guessing; owner checks; unguessable not authz. medium. tests.
- **Document ingestion**: uploader; malicious PDF; size/type + data; prompt-injection text stored but not applied. medium. tests.
- **Evidence integrity**: anyone; quote/source edit; `source_hash`, verification; invented evidence quarantined. high. tests.
- **Retrieval**: noise; distractor; filters + provenance + dedup. medium. benchmark.
- **LLM Shadow**: provider/doc; prompt injection; shadow separated; no operational; invented quarantined. high. tests.
- **RCA/CAPA**: AI; overclaim; sufficiency gate; candidate; CAPA gated. high. tests.
- **Approval**: AI/attacker; 403; `assert_human_approval`; atomic. high. tests. concurrency partial.
- **Audit**: admin; tamper; hash chain; atomic; local admin full rewrite limit. medium. tests. external checkpoint NOT IMPLEMENTED.
- **Database**: admin; FK/orphan; FK + integrity + backup. medium. tests.
- **Backup**: restore; corrupt backup; integrity checks + reject. partial. tests. corrupt auto partial.
- **Frontend**: user; unauthorized; API-only; PolicyEngine; no direct DB; no AI approval. medium. audit. 3 views NOT IMPLEMENTED.
- **Provider integration**: provider; compromise/leak; sanitized; no key in logs; no operational; retry. high. tests. OIDC NOT IMPLEMENTED.
- **Prompt injection**: doc; instruction; data; not instruction; no apply. high. tests.
- **Credential leakage**: logs; secret; env; sanitize; no artifacts. high. tests.

**Not a proof of security.**
