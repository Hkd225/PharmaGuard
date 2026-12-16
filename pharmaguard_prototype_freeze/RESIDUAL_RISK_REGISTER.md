# Residual risk register

| Risk ID | Deskripsi | Penyebab | Dampak | Kemungkinan | Tingkat | Kontrol ada | Kontrol tidak ada | Bukti | Mitigasi | Status | Butuh infra eksternal | Mitigation/acceptance |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R01 | Approval idempotency key | not added | duplicate approval risk | low-med | PARTIAL | atomic conditional | no key | tests | atomic update | NOT IMPLEMENTED | no | recommend |
| R02 | Full concurrent approval | not fully tested | race | med | PARTIAL | sqlite serialized + atomic | full test | tests | atomic | PARTIAL | no | test more |
| R03 | P50/P95/P99 not measured | no full load | unknown latency | med | NOT MEASURED | partial | full | report | measure | NOT MEASURED | maybe | measure |
| R04 | Backup corruption variants | partial | recovery risk | low | PARTIAL | integrity checks | auto test all | tests | reject invalid | PARTIAL | no | test |
| R05 | LLM grounding recall/false-quarantine | no labeled full | over-trust risk | med | PARTIAL | claim verify | metrics | results | quarantine | NOT MEASURED | maybe | labeled set |
| R06 | OIDC not implemented | not built | identity risk | med | NOT IMPLEMENTED | local token | OIDC/JWKS | assessment | future | NOT IMPLEMENTED | yes | external IdP |
| R07 | External signed audit checkpoint | not built | admin rewrite | low | NOT IMPLEMENTED | hash chain | external key | assessment | checkpoint | NOT IMPLEMENTED | yes | external KMS |
| R08 | Material Conflicts dashboard | not added | transparency | low | NOT IMPLEMENTED | API data | view | audit | add view | NOT IMPLEMENTED | no | build |
| R09 | Audit Trail dashboard | not added | transparency | low | NOT IMPLEMENTED | audit API | view | audit | add view | NOT IMPLEMENTED | no | build |
| R10 | LLM Shadow Inspection dashboard | not added | shadow confusion | low | NOT IMPLEMENTED | separate store | view | audit | add view | NOT IMPLEMENTED | no | build |
| R11 | Semantic retrieval at scale | partial | quality | med | PARTIAL | semantic backend | full scale | results | measure | PARTIAL | maybe | scale |
| R12 | External IdP not tested | no external | identity | med | NOT MEASURED | local | external test | assessment | test | NOT MEASURED | yes | test provider |
| R13 | Full-chain DB admin rewrite | local chain | tamper | low | limitation | chain | external | report | checkpoint | NOT IMPLEMENTED | yes | checkpoint |
| R14 | Independent validation not done | internal | trust | med | NOT MEASURED | tests | independent | protocol | protocol | NOT MEASURED | yes | independent review |

Mitigated ≠ removed; acceptance ≠ verified.
