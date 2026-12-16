# Independent validation protocol (not internal independent validation)

## Requirements
Python 3.14; no secrets; temp DB; synthetic data; packages rebuilt. No production DB. No credential in artifacts.

## Commands
```
python -m venv .venv
.venv/Scripts/python -m pip install -e . pymupdf uvicorn faiss-cpu numpy pytest
set PHARMAGUARD_DATA_DIR=<tmp>\data
set PYTHONPATH=D:\pharmaguard-ai\src
set PHARMAGUARD_LLM_BASE_URL=http://127.0.0.1:1
python -m pytest tests -q
```
E2E: `pharmaguard_synthetic_e2e/run_e2e.py --level medium|large|stress --run-id X --data-dir <tmp>`; S1–S9; check `PRAGMA database_list`.
Retrieval: `controlled_benchmark_v1/verify_hashes.py` + `run_benchmark.py`.
LLM Shadow (provider optional): `PHARMAGUARD_LLM_PROVIDER=hermes_proxy PHARMAGUARD_LLM_AGENT_MODE=shadow`; real provider separate.
Audit: `governance.audit_chain.verify_chain`. FK `PRAGMA foreign_key_check`. KG. Backup/restore `sqlite3.Connection.backup`.
Reading: `FINAL_STATUS.json`, `TEST_EVIDENCE_MATRIX.md`, `RESIDUAL_RISK_REGISTER.md`. NOT MEASURED/BLOCKED honest.
Separate: deterministic local; external provider; external IdP; independent security. **Not internal = independent.**
