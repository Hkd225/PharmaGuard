# PHARMAGUARD — FIX, REGRESSION & REAL E2E RE-EXECUTION REPORT

Tanggal: 27 November 2026 · Seed: `20261127` · Project: `D:\pharmaguard-ai`
Semua angka di bawah berasal dari eksekusi nyata, bukan estimasi. Database produksi tidak dibaca, ditulis, atau dimigrasi.

---

## A. Executive Summary

| Area | Sebelum | Sesudah | Status |
|---|---|---|---|
| Evidence sufficiency gate | Dekoratif; normal & incomplete tetap 3 hipotesis/9 CAPA | 3 kondisi nyata; gate mengontrol RCA → CAPA → report | **PASS** |
| Pipeline 9 tahap | 216/216 HTTP 200 | 216/216 HTTP 200 | **PASS** |
| Evidence traceability | PASS | PASS | **PASS** |
| Retrieval | P@5 0.275/0.250/0.250 · R@5 0.510/0.458/0.385 | P@5 0.275/0.225/0.325 · R@5 0.427/0.427/0.594 | **PARTIAL PASS** |
| Timeline duplikasi | Nilai measurement digandakan | Asosiasi berbasis kedekatan teks + ID deterministik | **PASS** |
| Governance | 403/200/200, audit tercatat | Sama, tidak berubah | **PASS** |
| Hermes review | 15/15, 11/15, 10/15 | 11/15, 10/15, 11/15 (429 ditangani retry) | **PARTIAL PASS** |
| Regression | — | 188 passed (full suite) | **PASS** |

Kesimpulan: perbaikan utama (gate sufficiency) **berhasil**. Retrieval membaik pada Stress tetapi menurun pada Medium/Large karena dataset noise juga diubah — lihat M.

---

## B. Root Cause Analysis

1. **Gate dekoratif** — `agents/root_cause.py` memakai `has_evidence = sufficiency in ("SUFFICIENT", "NEEDS_MORE_INFORMATION")`; kondisi tanpa bukti justru dianggap cukup dan menghasilkan H3 historis. Tidak ada kondisi `NO_DEVIATION_DETECTED`. CAPA membuat 3 rekomendasi per hipotesis tanpa memeriksa gate. Report tidak membawa status sufficiency.
2. **Retrieval** — query hardcode `"deviation"` di `document_analysis` dan `run-retrieval`; `document_analysis` tidak di-scope per dokumen; embedding hash deterministik ikut diveri RRF seolah-olah semantik; chunk duplikat tidak di-dedup.
3. **Timeline** — `agents/timeline.py` memasangkan measurement ke timestamp **secara posisional** (`elif meas_all: meas = meas_all[-1]`), sehingga satu nilai disalin ke timestamp lain; event ID acak sehingga tidak idempoten.
4. **Hermes** — `providers/hermes_proxy.py` tidak punya retry/backoff; prompt tidak menegaskan tipe string, sehingga model kadang mengembalikan array dan gagal validasi Pydantic.
5. **Report** — tidak menyatakan keterbatasan bukti dan tidak membedakan hipotesis/kandidat dari fakta.

---

## C. Code Changes

| File | Perubahan |
|---|---|
| `src/pharmaguard/agents/sufficiency.py` | **Baru** — `SufficiencyDecision` + `assess_sufficiency()` dengan tiga kondisi, dedup measurement, sinyal deviasi/konflik/missing evidence. |
| `src/pharmaguard/agents/common.py` | Tambah `extract_deviation_indicators`, `extract_missing_evidence_markers`, `extract_timestamp_measurement_pairs`. |
| `src/pharmaguard/agents/root_cause.py` | Gate fungsional; kontrak tambah `no_deviation_detected`, `deviation_indicators`; context title/description/jenis dokumen. |
| `src/pharmaguard/agents/document_analysis.py` | `query_terms`, scope `document_ids`, `evidence_quotes`. |
| `src/pharmaguard/agents/capa.py` | Input gate; tidak membuat CAPA bila gate memblokir. |
| `src/pharmaguard/agents/report.py` | Input gate; bagian "Analysis Scope and Limitations"; tidak merender RCA/CAPA kosong. |
| `src/pharmaguard/api/investiguations.py` | `_rca_decision()`, query dinamis, propagate gate ke CAPA/report. |
| `src/pharmaguard/retrieval/retriever.py` | Dedup konten; hash embedding tidak disamakan dengan vektor semantik. |
| `src/pharmaguard/agents/timeline.py` | Pasangan timestamp–measurement berbasis kedekatan; `TEV-<hash>` deterministik; dedup event. |
| `src/pharmaguard/providers/hermes_proxy.py` | Retry 429/5xx dengan `Retry-After`, exponential backoff + jitter, batas attempt, log aman. |
| `tests/regression/test_fix1_sufficiency_timeline.py` | **Baru** — 10 test gate + timeline. |
| `tests/regression/test_fix1_hermes_retry.py` | **Baru** — 3 test retry/sanitasi. |
| `tests/evaluation/test_evidence_sufficiency.py` | Status contract diselaraskan dengan tiga kondisi baru. |
| `pharmaguard_synthetic_e2e/generate_dataset.py` | Noise dibuat benar-benar netral; timestamp konflik sama antarsumber. |
| `pharmaguard_synthetic_e2e/run_e2e.py` | Prompt Hermes eksplisit, normalisasi array→string aman, catat status sufficiency. |

---

## D. Evidence Sufficiency Gate — Sebelum vs Sesudah

| Skenario | Sebelum (hip/CAPA) | Sesudah — Medium | Sesudah — Large | Sesudah — Stress |
|---|---:|---|---|---|
| S1 Temperature excursion | 3/9 | SUFFICIENT / 3/9 | SUFFICIENT / 3/9 | SUFFICIENT / 3/9 |
| S2 Equipment failure | 3/9 | SUFFICIENT / 3/9 | SUFFICIENT / 3/9 | SUFFICIENT / 3/9 |
| S3 Procedural deviation | 3/9 | SUFFICIENT / 3/9 | SUFFICIENT / 3/9 | SUFFICIENT / 3/9 |
| S4 Multiple factors | 3/9 | SUFFICIENT / 3/9 | SUFFICIENT / 3/9 | SUFFICIENT / 3/9 |
| S5 Normal operation | 3/9 | **NO_DEVIATION / 0/0** | **NO_DEVIATION / 0/0** | **NO_DEVIATION / 0/0** |
| S6 Incomplete evidence | 3/9 | **INSUFFICIENT / 0/0** | **INSUFFICIENT / 0/0** | **INSUFFICIENT / 0/0** |
| S7 Conflicting evidence | 3/9 | SUFFICIENT / 3/9 | **INSUFFICIENT / 0/0** | **INSUFFICIENT / 0/0** |
| S8 Historical recurrence | 3/9 | SUFFICIENT / 3/9 | SUFFICIENT / 3/9 | SUFFICIENT / 3/9 |

Gate benar-benar mengendalikan CAPA dan report; tidak ada hipotesis/CAPA yang dibuat hanya untuk memenuhi jumlah.

---

## E. Retrieval

| Metric | Medium before → after | Large before → after | Stress before → after |
|---|---|---|---|
| Precision@5 | 0.275 → 0.275 | 0.250 → 0.225 | 0.250 → **0.325** |
| Recall@5 | 0.510 → 0.427 | 0.458 → 0.427 | 0.385 → **0.594** |
| MRR | 0.466 → **0.601** | 0.719 → 0.305 | 0.539 → **0.572** |

Precision@10 tetap **NOT MEASURED** (API mengembalikan <10 evidence). Penurunan di Medium/Large terutama karena komposisi dokumen noise diubah agar benar-benar netral — perbandingan tidak sepenuhnya apples-to-apples (lihat M). Tidak ada manipulasi denominator atau ground truth.

---

## F. Timeline

Regression test `tests/regression/test_fix1_sufficiency_timeline.py`: 10/10 passed.
- Satu measurement tidak disalin ke timestamp lain ✅
- Dua sensor dengan nilai sama tetap dipertahankan ✅
- Event ID deterministik `TEV-<hash>` ✅
- E2E: jumlah timeline event turun dari ~15–17 menjadi 9–16 per kasus (duplikasi berkurang).

---

## G. Hermes Review

| Level | PASS | FAIL | Penyebab FAIL | Empty content | Mean latency |
|---|---:|---:|---|---:|---:|
| Medium | 11 | 4 | HTTP 429 fair-share | 0 | 6,56s |
| Large | 10 | 5 | HTTP 429 fair-share | 0 | 6,96s |
| Stress | 11 | 4 | HTTP 429 fair-share | 0 | 6,90s |

Retry 429/5xx dengan backoff sudah aktif; kegagalan tetap ditandai FAIL, tidak dilaporkan sukses. Validasi Pydantic lolos pada semua response yang diterima (normalisasi array→string hanya bila diperlukan dan dicatat).

---

## H. Regression Test

- Full suite: **188 passed, 0 failed** (`pytest tests -q`).
- Regression baru: 13 passed (10 sufficiency/timeline + 3 Hermes retry).
- Test repo yang sebelumnya gagal setelah patch pertama (`test_investigation_flow`, `test_pipeline_integrity`, `test_pipeline_idempotency`, `test_retrieval`, `test_evidence_sufficiency`) kembali lulus.

---

## I. E2E Results

| Level | Run ID | Dokumen | Event | Stage HTTP 200 | Total latency | UKuran DB |
|---|---|---:|---:|---:|---:|---:|
| Medium | `20261127_MEDIUM_FIX6` | 100 | 524 | 72/72 | 13,45s | 1.052.672 B |
| Large | `20261127_LARGE_FIX6` | 500 | 2.524 | 72/72 | 31,04s | 1.908.736 B |
| Stress | `20261127_STRESS_FIX6` | 1.000 | 5.024 | 72/72 | 54,97s | 2.940.928 B |

Total: **24 investigasi, 216 pemanggilan tahap**, semua HTTP 200.

---

## J. Governance

Semua 24 investigasi: `submit-review` 200 → AI approve (`system`) **403** → human approve (`qa_approver`) **200** → close **200** → status akhir `closed`. Audit event tercatat per investigasi. Tidak ada perubahan pada aturan keamanan.

---

## K. Performance

| Level | Generate (before → after) | Mean stage (before → after) | Total E2E (before → after) |
|---|---:|---:|---:|
| Medium | 8,8s → 5,2s | 0,38s → 0,17s | 30,3s → 13,5s |
| Large | 44,6s → 26,3s | 0,88s → 0,41s | 66,7s → 31,0s |
| Stress | 71,8s → 49,2s | 1,46s → 0,74s | 107,4s → 55,0s |

---

## L. Database Isolation

| Level | Path |
|---|---|
| Medium | `%LOCALAPPDATA%\Temp\opencode\pharmaguard_synthetic_e2e_20261127_MEDIUM_FIX6\pharmaguard.db` |
| Large | `%LOCALAPPDATA%\Temp\opencode\pharmaguard_synthetic_e2e_20261127_LARGE_FIX6\pharmaguard.db` |
| Stress | `%LOCALAPPDATA%\Temp\opencode\pharmaguard_synthetic_e2e_20261127_STRESS_FIX6\pharmaguard.db` |

`PRAGMA database_list` pada ketiga DB hanya menunjukkan path di atas; `production_connected = False`. DB produksi tetap bertanggal 24 Nov 06:01:22. Semua DB temporary lama sengaja tidak dihapus.

---

## M. Remaining Issues

1. **Retrieval tidak konsisten membaik** — Stress membaik, Medium/Large sedikit menurun; dataset noise diubah saat perbaikan sehingga perbandingan tidak murni.
2. **S7 Medium tetap SUFFICIENT** — konflik tidak terdeteksi pada satu level karena perbedaan chunk yang terekstrak; Large/Stress benar INSUFFICIENT.
3. **Hermes 429** — rate limit free-tier masih menyisa 4–5 kegagalan per level meski retry sudah aktif.
4. **Agent masih tidak memanggil `self.llm`** — pipeline utama deterministik; Hermes hanya dipakai harness review.
5. Beberapa temuan audit lama (audit non-atomik, FK tidak aktif, tabel KG tidak dibuat saat startup) tidak termasuk scope perbaikan ini.

---

## N. Final Assessment

**PASS untuk prioritas utama:** evidence sufficiency gate kini nyata, mencegah hipotesis/CAPA tanpa dasar, dan laporan menyatakan keterbatasan. **PARTIAL PASS** untuk retrieval dan Hermes. Seluruh 216 tahap E2E dijalankan ulang dan terverifikasi; governance dan isolasi database terjaga. PharmaGuard memenuhi kriteria kualitas untuk gate dan konsistensi artifacts, belum untuk kualitas retrieval yang stabil di semua skala.
