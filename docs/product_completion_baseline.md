# Product Completion Baseline (reconstructed)

Date: 2026-12-16 · Repository: `D:\pharmaguard-ai`

## Actual repository state
- Not a Git repository: no working-tree/staged/untracked view is available (no `git init` was run).
- Source changes after the PG-E2E-01 report:
  - `src/pharmaguard/api/investiguations.py` - association persisted before the state transition (PG-E2E-01 fix).
  - `tests/regression/test_document_association.py` - new regression test.
- Previous remediation changes remain: `agents/conflict.py`, `agents/sufficiency.py`, `verification/engine.py`, `api/evidence.py`, `main.py` and their tests.

## Actual regression result
| Run | Result |
|---|---|
| Before D1-D4 remediation | 395 passed |
| After D1-D4 | 405 passed |
| After PG-RA-01..04 | **409 passed / 0 failed / 0 skipped** (900.56s) |
| After PG-E2E-01 | First run: **UNKNOWN** - no pytest process, 0-byte log; wrapper stopped; one new run started |
| After PG-E2E-01 (restart) | PENDING - reported only when the process exits with real output |

Do not claim 410 passed until the restarted run completes.

## Outstanding defects
- No open CRITICAL/HIGH defect known after the PG-RA and PG-E2E-01 fixes (pending the restarted regression).
- Documented MEDIUM limitation: measurement pairing is conservative for unstructured rows (abstains).
- Accepted limitations: no shared evidence across investigations; local audit chain can be rewritten by a fully privileged DB admin without an external anchor.

## Current architecture
React + TypeScript + Vite SPA served by FastAPI at `/app` -> API -> PolicyEngine/RBAC/ownership -> orchestration (9 stages) -> 7 deterministic agents + sufficiency/conflict/coverage -> verification -> SQLite storage -> audit hash chain. Demo and Pilot data directories are separate; production is `D:\pharmaguard-ai\data\pharmaguard.db`.

## Existing capabilities
Investigation creation, document upload/library, 9-stage workflow, evidence materialization (`EV-*`), timeline, conflict and coverage assessment, 3-state sufficiency gate, RCA candidates, CAPA proposals, SOP consistency, draft report, human review/approval/close, audit trail with chain verification, local Pilot accounts, OIDC verifier + BFF (local test IdP), signed audit checkpoints (local), backup/restore validation, React workspace with Demo Center and Help Center.

## Missing capabilities
- PDF/DOCX report export (Markdown download only).
- Real external OIDC provider integration (no tenant/credentials).
- Real AWS KMS/S3 Object Lock checkpoint destination.
- Shared-evidence model (not implemented by design).
- Human usability evaluation (not performed).
- Independent validation (not performed).
- Validation package (URS, traceability matrix, formal test plan) only partially authored.

## Known environment restrictions
- Port 8000 is owned by another application (JANJITUNTAS AI); it must not be disturbed.
- No Microsoft Entra tenant or AWS account is available.
- No human participants or external evaluator are available in this environment.
- `.venv` is the working environment; Python 3.14.

## Production data isolation evidence
- All write-capable tests use isolated temporary databases (`PRAGMA database_list` checked in test suites).
- Demo (`%LOCALAPPDATA%\PharmaGuardAI\demo\data`) and Pilot (`...\pilot\data`) databases are preserved, not reset.
- `D:\pharmaguard-ai\data\pharmaguard.db` is not read or written by this work; no production migration or restore was run.
