# Forensic Diagnostics — F2 / D4 / F6 — 2026-11-21

Read-only investigation — no changes made during this phase.

## D4 — Root cause (unverified, 2 candidates)

| # | Candidato | Evidence |
|---|---|---|
| 1 | **`_ensure_timeline_columns()` — `except Exception: pass` swallows a real exception on the ALTER** | Code read: `sqlite.py:351-359` — migration wrapped in try/except with `pass` (line 360 — truncated read, line 359 shows `except`). |
| 2 | **Jalur migrasi tidak dipanggil — `init_db()` hanya pernah `create_all()` di sesi yang sudah lewat; migration kalahnya terhadap "table sudah ada"** | Code read: `init_db()` line 333-334 — `Base.metadata.create_all(bind=engine)` + `_ensure_timeline_columns()` — migration lari, tapi abaikan resultan (no verification of `PRAGMA` post-ALTER). |
| 3 | Engine/DB path lain | Rejected (A): `create_engine` grep — single engine, `D:\pharmaguard-ai\data\pharmaguard.db` via `PRAGMA database_list`. |

### D4 — Facts (CONFIRMED, runtime):
1. **DB path**: `D:\pharmaguard-ai\data\pharmaguard.db` (`PRAGMA database_list`) — matches app's engine.
2. **Missing columns**: `PRAGMA table_info(timeline_events)` → `['event_id','investigation_id','event_type','description','event_time','timezone','source_ref','evidence_ids','is_conflicting','source_agent_id','created_at']` — NO `entity/parameter/value/unit`.
3. **ORM**: `ORMTimelineEvent` (sqlite.py:221–236) — has the 4 new columns.
4. **Init path**: `init_db()` called from `main.py:34` (lifespan) + `evaluator.py:54` — migration path exists.
5. **Migration code**: `_ensure_timeline_columns()` (sqlite.py:337+) — `ALTER TABLE timeline_events ADD COLUMN` via `conn.execute` + `conn.commit()` — wrapped in `try/except: pass`.

### D4 — Strongest hypothesis (HYPOTHESIS — needs traceback):
The `ALTER` executes on the existing table but throws — or `create_all()` creates the table fresh with the OLD schema somewhere else — and the exception is swallowed by `except: pass`. **Fix: replace `pass` with `logger.exception(...)` and run `init_db()` in isolation to capture the real error.**

---

## F2 — Dangling RCA evidence `EV-4FBB7CDAB090` (UNVERIFIED root cause)

| # | Candidato | Status |
|---|---|---|
| A | **D4 cascade** — `list_timeline_events()` raises (missing columns) → timeline kosong → RCA H2 dari `observation_chunks` materialize → find miss → dangling | UNVERIFIED (belum jalan IDeterasi D4) |
| B | **Lookup mismatch** — timeline probe via source-hash vs RCA find via `(document_id, document_version, exact_quote)` — quote/version normalization → miss | UNVERIFIED |
| C | Old EV row — `EV-4FBB7CDAB090` diciptakan oleh `materialize()` sebelum bug D4 (hash lookup) — hilang dari evidence karena... — tidak, evidence tidak hapus. | UNVERIFIED — *needs a dump of evidence table for that EV* |

**Provenance trace (tahapan selanjutnya — read-only):**
```
EV-4FBB7CDAB090
 → evidence table global?  (SELECT * FROM evidence WHERE evidence_id = 'EV-4FBB7CDAB090')
 → evidence table investigation?  (SELECT investigation_id ...)
 → H2 list: RootCauseHypothesis.supporting_evidence_ids (DB dump per investigation)
 → _supporting_evidence_ids() find results (read evidence via get_evidence/session.get)
 → H2 supporting != evidence table rows?
```

---

## F6 — Unit test conflict (UNVERIFIED until full read)

`tests/unit/test_agents.py::test_generates_up_to_three_candidates` — fixture belum dibaca (read gagal dalam budget). Status: P2 — conflict antara produksi sufficiency (INSUFFICIENT untuk batch-only) dan test yang mengharapkan ≥1 hypothesis. **Fix per mandate sprint sebelumnya: update fixture dengan measurement + resolvable evidence.**

---

## What must happen next (Phase 2 — safe order)

1. **Instrument `_ensure_timeline_columns()`** — hapus `except: pass` → `logger.exception("Failed to migrate timeline_events", exc_info=True)`.
2. **Run `init_db()` on an isolated copy** of `D:\pharmaguard-ai\data\pharmaguard.db` (copy to `D:\pharmaguard-ai\data\pharmaguard_test_mig.db` — temporary, do NOT touch main).
   - Capture logs → traceback + SQL of failed/missing operations.
   - `PRAGMA table_info(timeline_events)` pada isolated DB → cek 4 kolom ada.
3. **If migration fails → FIX, rerun on isolated DB, verify.**
4. **Only then backup the real DB** (`D:\pharmaguard-ai-backups\pharmaguard_pre_migration_YYYYMMDD_HHMMSS.db`) via `sqlite3.Connection.backup()` (WAL-aware).
5. Apply migration to the real DB.
6. Verify + F2 revalidation (timeline read, RCA supporting ids resolve).

## Regression required after D4 done

- Timeline persistence round-trip test (ORM write/commit/reopen/read for `entity/parameter/value/unit`).
- `pytest tests/evaluation/test_timeline_persistence.py` (dibuat sprint ini, hubungannya dengan D4).
- F2 citation integrity rerun.

## Database baseline (from diagnostic)

```
PRAGMA database_list: ['D:\\pharmaguard-ai\\data\\pharmaguard.db']
timeline_events columns (WITHOUT): ['event_id','investigation_id','event_type',
 'description','event_time','timezone','source_ref','evidence_ids','is_conflicting',
 'source_agent_id','created_at']
```
