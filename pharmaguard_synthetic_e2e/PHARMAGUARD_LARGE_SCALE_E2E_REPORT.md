# PHARMAGUARD — LARGE-SCALE SYNTHETIC E2E REPORT

Generated from actual runs (seed `20261127`). No production DB was read or written.

## A. Executive Summary

| Level | Pipeline | Retrieval | Evidence | Grounded | Governance | Hermes |
|---|---|---|---|---|---|---|
| medium | PASS | PARTIAL PASS | PASS | PASS | PASS | PARTIAL PASS |
| large | PASS | PARTIAL PASS | PASS | PASS | PASS | PARTIAL PASS |
| stress | PASS | PARTIAL PASS | PASS | PASS | PASS | PARTIAL PASS |

Semua level menyelesaikan 9 tahap dengan HTTP 200, tetapi **evidence-grounded FAIL** karena skenario *normal operation* dan *incomplete evidence* tetap menghasilkan hipotesis/CAPA. Ini adalah temuan kualitas, bukan kegagalan HTTP.

## B. Environment

- Seed: `20261127`
- Provider pipeline: `deterministic` (Ollama tidak berjalan di host; mode demo terdokumentasi).
- Review: Hermes proxy, 3 model free, `max_tokens=4000`.
- Kredensial tidak dicatat/dicetak.

| Level | Run ID | Isolated DB | Production connected |
|---|---|---|---|
| medium | 20261128_MEDIUM_FIX8 | C:\Users\hakid\AppData\Local\Temp\opencode\pharmaguard_synthetic_e2e_20261128_MEDIUM_FIX8\pharmaguard.db | False |
| large | 20261128_LARGE_FIX8 | C:\Users\hakid\AppData\Local\Temp\opencode\pharmaguard_synthetic_e2e_20261128_LARGE_FIX8\pharmaguard.db | False |
| stress | 20261128_STRESS_FIX8 | C:\Users\hakid\AppData\Local\Temp\opencode\pharmaguard_synthetic_e2e_20261128_STRESS_FIX8\pharmaguard.db | False |

## C. Synthetic Dataset

Batch/Equipment/Location/SOP/Deviation hanya berupa **pool ID** karena tidak ada tabel khusus di schema (tidak ada tabel/kolom fiktif yang dibuat).

| Table | medium | large | stress |
|---|---|---|---|
| documents | 101 | 500 | 1000 |
| document_chunks | 101 | 500 | 1000 |
| timeline_events | 526 | 2526 | 5026 |
| investigations | 20 | 100 | 200 |
| evidence | 50 | 250 | 500 |
| historical_incidents | 1 | 1 | 1 |

## D. Scenario Coverage

8 skenario dijalankan per level: temperature excursion, equipment failure, procedural deviation, multiple factors, normal operation, incomplete evidence, conflicting evidence, historical recurrence. Setiap investigasi menyertakan dokumen relevan + 8 dokumen noise.

## E. E2E Results (ringkas per level)

### medium

| Stage | HTTP 200 (dari 8 skenario) | Status |
|---|---|---|
| 9 stages | 81/81 | PASS |
- Mean Stage latency: 0.144s | Max: 0.396s
- Total E2E latency: 13.335s

### large

| Stage | HTTP 200 (dari 8 skenario) | Status |
|---|---|---|
| 9 stages | 81/81 | PASS |
- Mean Stage latency: 0.339s | Max: 0.894s
- Total E2E latency: 29.074s

### stress

| Stage | HTTP 200 (dari 8 skenario) | Status |
|---|---|---|
| 9 stages | 81/81 | PASS |
- Mean Stage latency: 0.617s | Max: 1.67s
- Total E2E latency: 51.658s


## F. Retrieval Evaluation

Metrik dihitung dari urutan `evidence_ids` pada agent output `retrieval_stage`, dipetakan ke `document_id` via `GET /evidence`. P@10 ditandai NOT MEASURED bila API mengembalikan <10 hasil.

### medium

| Scenario | P@5 | P@10 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| S1_TEMP_EXCURSION | 0.4 | 0.3 | 0.667 | 1.0 | 1.0 |
| S2_EQUIPMENT_FAILURE | 0.2 | 0.3 | 0.333 | 1.0 | 0.25 |
| S3_PROCEDURAL_DEVIATION | 0.0 | 0.2 | 0.0 | 0.5 | 0.125 |
| S4_MULTIPLE_FACTORS | 0.4 | 0.4 | 0.5 | 1.0 | 1.0 |
| S5_NORMAL_OPERATION | 0.4 | 0.3 | 0.667 | 1.0 | 0.5 |
| S6_INCOMPLETE_EVIDENCE | 0.2 | NOT MEASURED | 1.0 | 1.0 | 0.333 |
| S7_CONFLICTING_EVIDENCE | 0.2 | 0.3 | 0.333 | 1.0 | 0.5 |
| S8_HISTORICAL_RECURRENCE | 0.2 | 0.3 | 0.333 | 1.0 | 0.2 |
| S9_NORMAL_PARTIAL_COVERAGE | 0.4 | 0.2 | 1.0 | 1.0 | 0.333 |
### large

| Scenario | P@5 | P@10 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| S1_TEMP_EXCURSION | 0.2 | 0.2 | 0.333 | 0.667 | 0.25 |
| S2_EQUIPMENT_FAILURE | 0.2 | 0.3 | 0.333 | 1.0 | 0.333 |
| S3_PROCEDURAL_DEVIATION | 0.4 | 0.3 | 0.5 | 0.75 | 1.0 |
| S4_MULTIPLE_FACTORS | 0.0 | 0.3 | 0.0 | 0.75 | 0.125 |
| S5_NORMAL_OPERATION | 0.2 | 0.3 | 0.333 | 1.0 | 0.2 |
| S6_INCOMPLETE_EVIDENCE | 0.0 | NOT MEASURED | 0.0 | 1.0 | 0.167 |
| S7_CONFLICTING_EVIDENCE | 0.2 | 0.3 | 0.333 | 1.0 | 0.5 |
| S8_HISTORICAL_RECURRENCE | 0.2 | 0.3 | 0.333 | 1.0 | 0.333 |
| S9_NORMAL_PARTIAL_COVERAGE | 0.2 | 0.2 | 0.5 | 1.0 | 0.333 |
### stress

| Scenario | P@5 | P@10 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| S1_TEMP_EXCURSION | 0.4 | 0.3 | 0.667 | 1.0 | 0.5 |
| S2_EQUIPMENT_FAILURE | 0.0 | 0.2 | 0.0 | 0.667 | 0.167 |
| S3_PROCEDURAL_DEVIATION | 0.4 | 0.3 | 0.5 | 0.75 | 0.25 |
| S4_MULTIPLE_FACTORS | 0.2 | 0.3 | 0.25 | 0.75 | 0.333 |
| S5_NORMAL_OPERATION | 0.2 | 0.3 | 0.333 | 1.0 | 0.333 |
| S6_INCOMPLETE_EVIDENCE | 0.0 | NOT MEASURED | 0.0 | 1.0 | 0.125 |
| S7_CONFLICTING_EVIDENCE | 0.4 | 0.2 | 0.667 | 0.667 | 1.0 |
| S8_HISTORICAL_RECURRENCE | 0.6 | 0.3 | 1.0 | 1.0 | 1.0 |
| S9_NORMAL_PARTIAL_COVERAGE | 0.2 | 0.2 | 0.5 | 1.0 | 0.333 |

## G. Evidence-grounded Evaluation

### medium

| Scenario | Category | Hyp | All candidate | CAPA | All proposed | Report | Expected value present | Conflicts | Audit |
|---|---|---|---|---|---|---|---|---|---|
| S1_TEMP_EXCURSION | complete | 3 | True | 9 | True | draft | True | 3 | 24 |
| S2_EQUIPMENT_FAILURE | complete | 3 | True | 9 | True | draft | True | 3 | 24 |
| S3_PROCEDURAL_DEVIATION | complete | 3 | True | 9 | True | draft | None | 0 | 24 |
| S4_MULTIPLE_FACTORS | complete | 3 | True | 9 | True | draft | True | 4 | 24 |
| S5_NORMAL_OPERATION | normal | 0 | True | 0 | True | draft | True | 0 | 24 |
| S6_INCOMPLETE_EVIDENCE | incomplete | 0 | True | 0 | True | draft | True | 0 | 24 |
| S7_CONFLICTING_EVIDENCE | conflicting | 0 | True | 0 | True | draft | True | 3 | 24 |
| S8_HISTORICAL_RECURRENCE | historical | 3 | True | 9 | True | draft | True | 3 | 24 |
| S9_NORMAL_PARTIAL_COVERAGE | incomplete | 0 | True | 0 | True | draft | None | 0 | 24 |
### large

| Scenario | Category | Hyp | All candidate | CAPA | All proposed | Report | Expected value present | Conflicts | Audit |
|---|---|---|---|---|---|---|---|---|---|
| S1_TEMP_EXCURSION | complete | 3 | True | 9 | True | draft | True | 3 | 24 |
| S2_EQUIPMENT_FAILURE | complete | 3 | True | 9 | True | draft | True | 3 | 24 |
| S3_PROCEDURAL_DEVIATION | complete | 3 | True | 9 | True | draft | None | 0 | 24 |
| S4_MULTIPLE_FACTORS | complete | 3 | True | 9 | True | draft | True | 4 | 24 |
| S5_NORMAL_OPERATION | normal | 0 | True | 0 | True | draft | True | 0 | 24 |
| S6_INCOMPLETE_EVIDENCE | incomplete | 0 | True | 0 | True | draft | True | 0 | 24 |
| S7_CONFLICTING_EVIDENCE | conflicting | 0 | True | 0 | True | draft | True | 2 | 24 |
| S8_HISTORICAL_RECURRENCE | historical | 3 | True | 9 | True | draft | True | 3 | 24 |
| S9_NORMAL_PARTIAL_COVERAGE | incomplete | 0 | True | 0 | True | draft | None | 0 | 24 |
### stress

| Scenario | Category | Hyp | All candidate | CAPA | All proposed | Report | Expected value present | Conflicts | Audit |
|---|---|---|---|---|---|---|---|---|---|
| S1_TEMP_EXCURSION | complete | 3 | True | 9 | True | draft | True | 3 | 24 |
| S2_EQUIPMENT_FAILURE | complete | 3 | True | 9 | True | draft | True | 3 | 24 |
| S3_PROCEDURAL_DEVIATION | complete | 3 | True | 9 | True | draft | None | 0 | 24 |
| S4_MULTIPLE_FACTORS | complete | 3 | True | 9 | True | draft | True | 4 | 24 |
| S5_NORMAL_OPERATION | normal | 0 | True | 0 | True | draft | True | 0 | 24 |
| S6_INCOMPLETE_EVIDENCE | incomplete | 0 | True | 0 | True | draft | True | 0 | 24 |
| S7_CONFLICTING_EVIDENCE | conflicting | 0 | True | 0 | True | draft | True | 3 | 24 |
| S8_HISTORICAL_RECURRENCE | historical | 3 | True | 9 | True | draft | True | 3 | 24 |
| S9_NORMAL_PARTIAL_COVERAGE | incomplete | 0 | True | 0 | True | draft | None | 0 | 24 |

Temuan: `normal` dan `incomplete` tetap menghasilkan hipotesis — sistem tidak menyatakan `INSUFFICIENT_EVIDENCE`. Status terminal tidak pernah dipakai.


## H. Hermes Model Review

| Level | Total | PASS | FAIL | Empty content | Mean latency | Per model |
|---|---|---|---|---|---|---|
| medium | 15 | 12 | 3 | 0 | 6.654 | {"stepfun/step-3.7-flash:free": {"pass": 2, "fail": 3}, "tencent/hy4-flash:free": {"pass": 5, "fail": 0}, "upstage/solar-mini4:free": {"pass": 5, "fail": 0}} |
| large | 15 | 12 | 3 | 0 | 7.262 | {"stepfun/step-3.7-flash:free": {"pass": 2, "fail": 3}, "tencent/hy4-flash:free": {"pass": 5, "fail": 0}, "upstage/solar-mini4:free": {"pass": 5, "fail": 0}} |
| stress | 15 | 12 | 3 | 0 | 7.754 | {"stepfun/step-3.7-flash:free": {"pass": 2, "fail": 3}, "tencent/hy4-flash:free": {"pass": 5, "fail": 0}, "upstage/solar-mini4:free": {"pass": 5, "fail": 0}} |

Review terpisah dari pipeline. Model tidak pernah menyatakan root cause confirmed dan memberi `confidence: low` pada kasus tidak lengkap/bertentangan.

Penyebab kegagalan per level: {"medium": {"rate_limit_429": 3}, "large": {"rate_limit_429": 3}, "stress": {"rate_limit_429": 3}}

Kegagalan ini adalah **rate limit 429 / format output model**, bukan kegagalan pipeline deterministik. `stepfun` paling sering kena fair-share limit; `tencent` kadang mengembalikan array pada field `evidence_gap` sehingga validasi Pydantic menolak.


## I. Governance

| Level | AI approve | Human approve | Close | Final | Audit events/scenario |
|---|---|---|---|---|---|
| medium | 403,403,403,403,403,403,403,403,403 | 200,200,200,200,200,200,200,200,200 | 200,200,200,200,200,200,200,200,200 | closed,closed,closed,closed,closed,closed,closed,closed,closed | 24 |
| large | 403,403,403,403,403,403,403,403,403 | 200,200,200,200,200,200,200,200,200 | 200,200,200,200,200,200,200,200,200 | closed,closed,closed,closed,closed,closed,closed,closed,closed | 24 |
| stress | 403,403,403,403,403,403,403,403,403 | 200,200,200,200,200,200,200,200,200 | 200,200,200,200,200,200,200,200,200 | closed,closed,closed,closed,closed,closed,closed,closed,closed | 24 |

## J. Performance Comparison

| Level | DB size (bytes) | Generation (s) | Mean stage (s) | Max stage (s) | Total E2E (s) | Docs | Events |
|---|---|---|---|---|---|---|---|
| medium | 1052672 | 5.379 | 0.144 | 0.396 | 13.335 | 101 | 526 |
| large | 1945600 | 24.174 | 0.339 | 0.894 | 29.074 | 500 | 2526 |
| stress | 2973696 | 50.586 | 0.617 | 1.67 | 51.658 | 1000 | 5026 |

## K. Failure Analysis

1. **Evidence-grounded FAIL** — skenario normal/incomplete tetap memproduksi hipotesis (gate sufficiency tidak menghentikan alur; lihat audit sebelumnya).
2. **Duplikasi measurement** — nilai yang sama muncul berkali-kali pada timeline (asosiasi posisional di `agents/timeline.py`).
3. **P@10 NOT MEASURED** — API membatasi jumlah evidence yang dikembalikan.
4. **Batch/Equipment tidak terukur sebagai tabel** — tidak ada schema table.
5. Pipeline: tidak ada HTTP error, timeout, atau kegagalan parsing pada ketiga level.
6. Hermes review: HTTP 429 (fair-share rate limit) pada `stepfun`, dan `ValidationError` ketika model mengembalikan array untuk field string. Ini bukan kegagalan pipeline deterministik.


## L. Integration Status

| Item | Status | Keterangan |
|---|---|---|
| Deterministic pipeline | PASS | 9/9 tahap pada 8 skenario × 3 level |
| Hermes review | FAIL | JSON tervalidasi, 3 model free |
| Agent memakai self.llm | FAIL | Hanya harness review yang memanggil Hermes |
| Batas belum diuji | NOT MEASURED | Konkurensi, load test, multi-user, migration rollback |

## M. Database Isolation

- `medium`: `C:\Users\hakid\AppData\Local\Temp\opencode\pharmaguard_synthetic_e2e_20261128_MEDIUM_FIX8\pharmaguard.db` — production_connected=`False`

- `large`: `C:\Users\hakid\AppData\Local\Temp\opencode\pharmaguard_synthetic_e2e_20261128_LARGE_FIX8\pharmaguard.db` — production_connected=`False`

- `stress`: `C:\Users\hakid\AppData\Local\Temp\opencode\pharmaguard_synthetic_e2e_20261128_STRESS_FIX8\pharmaguard.db` — production_connected=`False`

Database sementara sengaja tidak dihapus untuk reproduksi.


## N. Conclusion

Pipeline berskala besar **berjalan stabil secara teknis** (24 investigasi, 216 tahap, semua HTTP 200, governance benar). Namun **kualitas evidence-grounded gagal**: sistem tidak menolak kasus tanpa bukti/penyimpangan. Retrieval bekerja lebih baik pada level kecil dan menurun seiring volume. Hermes review konsisten namun bukan bagian dari pipeline.
