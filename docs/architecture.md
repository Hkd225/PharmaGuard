# PharmaGuard AI — Architecture (Phase 1 — Foundation, 2026-11-21)

```
C:\Users\muham\AppData\Local\Python\pythoncore-3.14-64\python.exe   ← 3.14.4 runtime
D:\pharmaguard-ai\.venv/Scripts/python.exe                          ← project venv (--system-site-packages)
D:\pharmaguard-ai/
├── pyproject.toml, README.md, LICENSE, .env.example, .gitignore
├── src/pharmaguard/
│   ├── domain/        Pydantic models (master §6), enums.py, ids.py (deterministic
│   │                  identity, §2.4), contracts.py (typed agent I/O, §4), settings.py
│   ├── storage/       sqlite.py — SQLite via SQLAlchemy (master §8); append-only
│   │                  audit_events (§9.4); ORM leaks nothing into other layers
│   └── main.py        FastAPI app — /health, /api/v1/meta (§7/§10)
├── tests/unit/        domain models (§6), settings (§7), storage (§8) — 80+ tests
├── data/              data_dir (local-first, §8)
└── docs/architecture.md
```

## Decisions taken (Phase 0 → 1)

1. **Target:** `D:\pharmaguard-ai` (no pharmaguard existed on D:; verified by recursive search).
2. **Runtime:** Python 3.14.4. New venv `D:\pharmaguard-ai\.venv` with
   `--system-site-packages` (baseline: chromadb 1.5.9, faiss-cpu 1.13.2, networkx 3.6.1,
   pydantic 2.13.4, pydantic-settings 2.14.1, pymupdf, sentence-transformers, torch,
   transformers, uvicorn 0.46.0 — verified via `importlib.util.find_spec`).
3. **Installed in Phase 1:** fastapi, sqlalchemy, rank-bm25, python-docx, pytest-cov.
   - Verified empirically: `create_engine("sqlite:///D:/...")` works on Windows
     (`url.database == "D:/..."`) — hence `Settings.db_url` uses the as_posix form.
   - Not needed: openai/langchain — httpx-based OpenAI-compatible provider comes
     later (master §7); no `pandas` — stdlib `csv` for CSV extraction (master §A).
4. **Local LLM:** Ollama 0.40.16 (server up) — models: `qwen3.5:4b`, `granite4.2:latest`,
   `lfm3-omni:latest` (multimodal), `nomic-embed-text:latest` +
   `nomic-embed-text-v2-moe:latest` (local embeddings).
5. **Storage:** SQLite via SQLAlchemy (master §8). Tables Phase 1:
   `investigations`, `human_reviews`, `audit_events`. Others added per phase.
6. **Prompt-injection baseline:** typed+validated `AgentOutput` contracts (§4) +
   untrusted-data handling (§9.2) — enforcement from Phase 5.
7. **Dashboard:** Streamlit (Phase 7) — FastAPI core is always available.

## Security notes (Phase 1)

- No credentials in code — env-only (`.env`), `SecretStr` in `Settings` (§9.1).
- `audit_events` insert-only by convention; tamper-evident hash chaining reserved
  (§9.4, documented in docs/limitations.md).
- `/api/v1/meta` returns no secrets — metadata only.

## Limitations (current)

- PoC scale; Phase 1 = skeleton + core tables only.
- CPU-only inference expected (16GB RAM; HyperVisorPresent=False).
