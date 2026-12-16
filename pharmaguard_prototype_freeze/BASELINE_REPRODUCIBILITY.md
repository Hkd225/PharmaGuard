# Baseline reproducibility
- Full regression re-run; expected baseline 238 passed/0/0.
- Actual this freeze run: see `FINAL_STATUS.json`.
- E2E reference: prior 27/243 S1–S9 M/L/S; not re-fabricated.
- Isolated temp DB; `PRAGMA database_list`, `integrity_check`, `foreign_key_check`.
- If results differ: record diff; don't edit assertions; identify env/source/nondeterminism.
