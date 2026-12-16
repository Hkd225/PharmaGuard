# PharmaGuard AI — Evaluation Protocol (Phase 8)

Master sections: **§8** (Evaluation), **§12** (Metrics), **§13** (Synthetic
data), **§14** (E2E), **§15** (Limitations).

## 1. What is evaluated

The evaluation package lives in `src/pharmaguard/evaluation/`:

- `dataset.py` — `load_synthetic_dataset()` loads the scenario files from
  `data/synthetic/ground_truth/investiguations/*.json` (plus the document
  list from `data/synthetic/documents/*.pdf`). Each scenario file carries its
  own `expected` ground truth — the counts the system should produce in
  deterministic mode.
- `metrics.py` — pure functions (master §12): `workflow_completion_rate`,
  `evidence_coverage`, `evidence_quote_correctness`, `rca_quality`,
  `capa_recommendation_quality`, plus the scenario counters.
- `evaluator.py` — `EvaluationRunner`. It runs the **real API end-to-end** in
  deterministic mode (master §7: no external LLM) per scenario:
  upload documents → create investigation → associate documents
  (→ DOCUMENT_COLLECTION) → run-analysis → run-retrieval → run-historical →
  run-timeline → run-rca → run-verify → run-capa → run-sop-consistency →
  run-report → submit-review → human approve → close (master §14). It then
  measures the §12 metrics against the scenario's `expected` values.
- `scripts/generate_synthetic_data.py` — regenerates the fictional dataset
  (master §13). The generator's `expected` values are kept in sync with the
  scenario files.

## 2. Invariants (master §12/§14/§15)

- **Synthetic and fictional data only** (master §13): evaluation runs against
  `data/synthetic/` documents; no real clinical data is ever used.
- **Deterministic mode** (master §7): the evaluator never calls Ollama;
  retrieval uses the deterministic embedding fallback where needed.
- **Ground truth is never manipulated to make the system look better**: the
  `expected` values in `data/synthetic/ground_truth/investiguations/*.json`
  and the generator record observed deterministic behavior; when behavior
  changes they are updated honestly (with a note in `docs/limitations.md`).
- **Human gates hold**: AI never approves/rejects/closes (403, master §5/§6) —
  the E2E chain (master §14) is re-run by the evaluator as part of every
  scenario.

## 3. Latest run (2026-11-21)

```
scenarios: 10
workflow_completion_rate: 1.0
avg_duration_seconds: ~12.6
expected_vs_actual mismatches: 0
```

Expected vs actual per scenario: `timeline_events: 1`, `hypotheses: 2`,
`capa_recommendations: 6` — the system matches the recorded ground truth.

Run:

```bash
D:\pharmaguard-ai\.venv\Scripts\python.exe -c "from pharmaguard.evaluation.evaluator import EvaluationRunner; print(EvaluationRunner().run_all()['summary'])"
```

`EvaluationRunner.save_report(path, report)` persists the JSON report.
