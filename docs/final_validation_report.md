# Final Validation Report

Date: 2026-12-08 · Project: `D:\pharmaguard-ai`
Release target: **DEMO-READY - SYNTHETIC PoC** (not production-ready, not GMP-compliant)

## 1. Full regression ledger

```text
FULL REGRESSION LEDGER
Command:        .venv\Scripts\python.exe -m pytest tests -q
                (uv is not the project toolchain here: no uv.lock; equivalent pytest command used)
Start:          2026-12-08 (background run)
End:            2026-12-08
Process status: exited normally
Execution timeout: none (1800s allowance)
Pytest exit code: 0
Collected:      all tests under tests/
Passed:         295
Failed:         0
Skipped:        0
Warnings:       2 (fitz deprecation, starlette/httpx deprecation - environment only)
Duration:       713.14s (0:11:53)
Output artifact: %TEMP%\opencode\full_transform_final.log
Database path:  pytest temp data dir (tests/conftest.py); demo DB separate; production untouched
```

Previous baseline 287 -> 290 (Demo Center UI tests) -> 292 (defect fixes) -> 294 (DEMO-02/DEMO-04 tests) -> **295** (onboarding/Help Center UI test).

## 2. Source audit

- Frozen manifest: `pharmaguard_prototype_freeze/SOURCE_MANIFEST.json` (308 files, SHA-256 verified identical at handover).
- Git: not a repository (verified); no commit/tag created.
- Changes in this sprint are tracked in `docs/final_defect_inventory.md`.

## 3. Defect inventory

See `docs/final_defect_inventory.md`:

- CRITICAL: 0, HIGH: 0.
- MEDIUM: 4 found, 3 fixed (DEF-03 document version list, DEF-04 fail-closed stage), 1 documented (DEF-05 measurement pairing heuristic).
- LOW: 3 fixed (DEF-01/02 silent handlers; plus DEF-01 area).
- Observations: 6 accepted limitations.

## 4. Demo scenarios (runtime, AppTest + live API)

| Scenario | Gate result | Verified |
|---|---|---|
| DEMO-01 | SUFFICIENT_EVIDENCE | YES |
| DEMO-02 | INSUFFICIENT_EVIDENCE | YES |
| DEMO-03 | NO_DEVIATION_DETECTED | YES |
| DEMO-04 | INSUFFICIENT_EVIDENCE | YES |

`tests/regression/test_demo_center_apptest.py`: 5 passed.

## 5. Nine-stage pipeline

All 9 stages return HTTP 200 in E2E (27 investigations / 243 stages per verified run) and through the full UI workflow AppTest (create -> 9 stages -> submit -> approve -> close, status verified via API).

## 6. UI/UX

- 15 pages navigable (AppTest asserts the exact list).
- Full UI workflow AppTest passed.
- Approval controls restricted to valid states (`human_review` for approve/reject, `approved` for close).
- No AI approval button.
- API error states displayed (no raw traceback).

## 7. Governance and security

- AI/system approve: 403, no mutation.
- Unauthorized human: denied by RBAC.
- Authorized `qa_approver`: approve 200, close 200.
- Token mode: missing/invalid/expired/wrong secret/wrong issuer rejected; forged X-Actor-* ignored.
- Idempotency: same key -> prior result + single audit event.

## 8. Database

| Item | Result |
|---|---|
| Demo DB | `%LOCALAPPDATA%\PharmaGuardAI\demo\data\pharmaguard.db` - integrity ok, FK 0, backed up |
| Production DB | `D:\pharmaguard-ai\data\pharmaguard.db` - not modified (mtime 2026-11-24) |
| Foreign keys | enabled on every connection |
| Backup/restore | valid/invalid variants tested (9 tests) |

## 9. Startup / shutdown

- Launcher: `scripts/run_pharmaguard_demo.ps1` - API 200, dashboard 200.
- Two full start/stop cycles: ports released after each, no orphan processes.
- Reset script: refuses without `-Confirm` and while the demo runs; no data deleted.

## 10. Fresh environment

Fresh isolated venv install (`pip install -e .`) succeeded earlier in this sprint; `faiss` and `numpy` now declared. No unrelated upgrades.

## 11. Documentation

`QUICKSTART.md`, `USER_GUIDE.md`, `DEMO_WALKTHROUGH.md`, `TROUBLESHOOTING.md`, `RELEASE_CHECKLIST.md`, `residual_risk_register.md`, `final_defect_inventory.md`, `final_user_acceptance_checklist.md`, this report.

## 12. Unresolved / NOT MEASURED

- OIDC real provider (R01): NOT MEASURED.
- External signed checkpoint (R02): NOT IMPLEMENTED.
- Approval idempotency/concurrency: MITIGATED, not all race permutations tested.
- P50/P95/P99 at high concurrency: partial.
- LLM grounding recall / false quarantine: NOT MEASURED.
- Semantic retrieval at scale: PARTIAL.
- Human usability evaluation: NOT PERFORMED.
- Independent validation: NOT PERFORMED.
- Privileged DB admin full-chain rewrite: ACCEPTED LIMITATION.

## 13. Verdict

**DEMO-READY - SYNTHETIC PoC** for the verified scope. Not production-ready. Not GMP-compliant. Independent validation not performed.
