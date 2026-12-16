# PharmaGuard AI — Autonomous GMP Deviation & CAPA Investigation Assistant

*Evidence-grounded, permission-controlled, auditable AI investigation system —
Proof of Concept (master engineering prompt, v0.1.0; Phases 0-8 complete).*

> **Statement of scope (per master prompt §16-18):** This is an *investigation
> assistant* for pharmaceutical Quality teams. It never independently releases
> or rejects a batch, approves a deviation, closes a CAPA, changes manufacturing
> instructions, or authorizes production. The human investigator remains the
> final authority. AI proposals are distinct from human-approved decisions in
> every artifact it produces.

## Quick start (local, demo mode)

```bash
# from D:\pharmaguard-ai (venv is ready: D:\pharmaguard-ai\.venv)
D:\pharmaguard-ai\.venv\Scripts\python.exe -m pip install -e .
cp .env.example .env                # edit as needed
D:\pharmaguard-ai\.venv\Scripts\python.exe -m pytest          # run tests
D:\pharmaguard-ai\.venv\Scripts\python.exe -m uvicorn pharmaguard.main:app --reload
# then: curl http://127.0.0.1:8000/health
```

## Architecture (Phase 1)

```
domain/           Pydantic models + enums + contracts + settings (master §6)
storage/          SQLite via SQLAlchemy (master §8)
api/              FastAPI endpoints (master §7/§10)
main.py           application entry point
```

## Status

| Phase | Status |
|-------|--------|
| 0 — Repository audit & plan (`docs/architecture.md`, this file) | ✅ done |
| 1 - Foundation (skeleton, config, domain models, storage, tests) | done |
| 2 - Document Intelligence (loaders, extraction, versioning, chunking, classifier) | done |
| 3 - Hybrid Retrieval (BM25 + FAISS, RRF, Recall@K) | done |
| 4 - Knowledge Graph (typed nodes/edges, networkx) | done |
| 5 - Investigation Agents (7 agents, typed AgentOutput contracts) | done |
| 6 - Governance (state machine, RBAC, human-only approvals, append-only audit) | done |
| 7 - API (21 routes) + Streamlit dashboard | done |
| 8 - Evaluation (EvaluationRunner, 10 synthetic scenarios, deterministic metrics) | done |

## Limitations (see docs/limitations.md)

- PoC scale: single user, SQLite, ≤ few hundred documents.
- Local inference via Ollama (CPU); fallback "deterministic demo mode"
  without any LLM provider (master §7).

## Security

- Secrets via environment variables (`.env`); see `.env.example`.
- Prompt injection protection for documents (master §9.2) — implemented as
  typed/validated agent contracts from Phase 5.
- No credentials are committed (master rule #12).
