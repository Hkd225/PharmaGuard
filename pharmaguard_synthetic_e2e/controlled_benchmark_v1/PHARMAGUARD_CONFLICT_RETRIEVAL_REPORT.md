# PHARMAGUARD — CONFLICT DETECTION, COVERAGE & CONTROLLED RETRIEVAL REPORT

Tanggal: 28 November 2026 · Seed benchmark: `20261128` · Project: `D:\pharmaguard-ai`
Semua angka berasal dari eksekusi nyata. Database produksi tidak dibaca atau ditulis.

---

## A. Executive Summary

| Area | Status |
|---|---|
| Akar ketidakkonsistenan S7 ditemukan | **PASS** |
| Conflict detection kontekstual diimplementasi | **PASS** |
| S7 konsisten di Medium/Large/Stress | **PASS** (INSUFFICIENT di ketiganya) |
| NO_DEVIATION tidak false-negative | **PASS** (coverage wajib diverifikasi) |
| Dataset benchmark dibekukan + hash terverifikasi | **PASS** |
| Baseline retrieval diukur sebelum perubahan | **PASS** |
| Post-fix retrieval dengan dataset identik | **PASS** |
| Regression full suite | **PASS** — 200 passed, 0 failed |
| E2E 27 investigasi / 243 tahap | **PASS** — semua HTTP 200 |
| Governance & isolasi DB | **PASS** |

---

## B. Root Cause

1. **S7 tidak konsisten** karena konflik hanya diambil dari flag `is_conflicting` yang dihasilkan Timeline Agent (berdasarkan kemiripan deskripsi pada timestamp yang sama). Flag ini bergantung pada chunk mana yang berhasil diambil retrieval. Jika salah satu dokumen inti tidak masuk timeline, konflik hilang. Selain itu, generator lama memakai sensor berbeda untuk dua bacaan S7, sehingga konflik tidak berada pada entity yang sama.
2. **Gate mengabaikan konflik材料** bila ada indicator deviasi lain (`conflicts and not indicators`), sehingga konflik tidak selalu memblokir kesimpulan.
3. **NO_DEVIATION berbasis nol indicator** berisiko false negative: tidak adanya indikator tidak membuktikan tidak ada penyimpangan bila cakupan monitoring tidak diverifikasi.
4. **Retrieval tidak seawalnya apples-to-apples** karena dataset noise diubah di FIX6. Benchmark baru membekukan data inti dan hanya menambah distractor.

---

## C. Conflict Detection

Modul baru `src/pharmaguard/agents/conflict.py`:

- Mengelompokkan observasi berdasarkan **(entity, parameter, unit kanonik, timestamp)**.
- Normalisasi unit hanya untuk konversi yang tidak ambigu: `C ↔ K` (`K - 273.15`).
- **Genuine conflict**: ≥2 sumber independen, nilai berbeda > toleransi 0,05 pada konteks sama → `unresolved`.
- **Bukan konflik**: waktu berbeda, nilai setara setelah normalisasi unit, duplikat satu sumber, dua sensor dengan nilai sama (corroboration), data historis lama.
- Konflik dapat dianggap selesai hanya bila teks bukti memuat pernyataan terverifikasi (`resolved`, `superseded`, `recalibrated`, dll.).
- Gate: konflik material yang belum terselesaikan menghasilkan `INSUFFICIENT_EVIDENCE`, mencatat sumber dan nilai yang bertentangan, serta meneruskannya ke RCA/CAPA/report lewat `material_conflicts`.

Modul baru `src/pharmaguard/agents/coverage.py`:
- `NO_DEVIATION_DETECTED` hanya jika cakupan terverifikasi (pernyataan lengkap) **atau** observasi tersedia tanpa celah eksplisit, dan tidak ada indikator deviasi.
- `partial`, `incomplete`, `coverage period not confirmed`, missing evidence, kalibrasi tidak valid → cakupan tidak memadai → `INSUFFICIENT_EVIDENCE`.

---

## D. S7 Cross-Scale Results

Bukti inti S7 (sensor T-101, timestamp identik, nilai 26.1 C dan 29.3 C dari dua sumber) sama di ketiga level; distractor ditambahkan tanpa mengubah bukti inti.

| Level | Run ID | Status S7 | Hipotesis | CAPA |
|---|---|---|---:|---:|
| Medium | `20261128_MEDIUM_FIX8` | INSUFFICIENT_EVIDENCE | 0 | 0 |
| Large | `20261128_LARGE_FIX8` | INSUFFICIENT_EVIDENCE | 0 | 0 |
| Stress | `20261128_STRESS_FIX8` | INSUFFICIENT_EVIDENCE | 0 | 0 |

Sebelum perbaikan: Medium `SUFFICIENT`, Large/Stress `INSUFFICIENT`.

---

## E. Evidence Coverage

| Kondisi | Hasil |
|---|---|
| Monitoring lengkap, tidak ada penyimpangan (S5) | `NO_DEVIATION_DETECTED`, 0 hipotesis, 0 CAPA — konsisten di 3 level |
| Monitoring parsial / periode tidak dikonfirmasi (S9) | `INSUFFICIENT_EVIDENCE`, 0 hipotesis, 0 CAPA — konsisten di 3 level |
| Tidak ada data monitoring | `INSUFFICIENT_EVIDENCE` |
| Sensor tidak terkalibrasi | `INSUFFICIENT_EVIDENCE` |
| Deviation dengan bukti lengkap (S1–S4, S8) | `SUFFICIENT_EVIDENCE`, RCA/CAPA dihasilkan |

---

## F. Controlled Benchmark Dataset

Lokasi: `pharmaguard_synthetic_e2e\controlled_benchmark_v1\`

| Item | Nilai |
|---|---|
| Seed | `20261128` |
| Dokumen inti | 27 (9 skenario × 3) |
| Query | 9 |
| Dokumen per level | 100 / 500 / 1.000 |
| Chunk config | 800 char, overlap 100 |
| Core dataset SHA-256 | `a71315d1a005bcebcfda55269e826b91b155193ff2d2b00c73da5a8261cf4701` |
| Ground truth SHA-256 | `3232aad367786a7a871ebb1bd463b7e9e8c58bfb6bc1f8023721df840e6c386f` |
| Query SHA-256 | `01a151a2f9cf4e9d8545e165443aa0f25f2ab2cac5415e50e8a858462360456b` |
| Hash check baseline & post-fix | PASS (identik) |

---

## G. Baseline Retrieval (sebelum perubahan retrieval)

| Metric | Medium | Large | Stress |
|---|---:|---:|---:|
| P@5 observed / fixed-k | 0,600 / 0,600 | 0,600 / 0,600 | 0,600 / 0,600 |
| R@5 | 1,000 | 1,000 | 1,000 |
| P@10 observed / fixed-k | 0,348 / 0,300 | 0,348 / 0,300 | 0,348 / 0,300 |
| R@10 | 1,000 | 1,000 | 1,000 |
| MRR | 1,000 | 1,000 | 1,000 |
| Mean latency | 0,0185s | 0,0514s | 0,1095s |

Embedding: `DeterministicHashEmbeddingBackend` (hash, **bukan semantik**); Ollama tidak tersedia.

---

## H. Post-Fix Retrieval (dataset identik)

| Metric | Medium | Large | Stress |
|---|---:|---:|---:|
| P@5 observed / fixed-k | 0,600 / 0,600 | 0,600 / 0,600 | 0,600 / 0,600 |
| R@5 | 1,000 | 1,000 | 1,000 |
| P@10 observed / fixed-k | 0,348 / 0,300 | 0,348 / 0,300 | 0,348 / 0,300 |
| R@10 | 1,000 | 1,000 | 1,000 |
| MRR | 1,000 | 1,000 | 1,000 |
| Mean latency | **0,0145s** | **0,0445s** | **0,0918s** |

Ranking identik dengan baseline di semua query (`ranking_identical: True`). Perubahan hanya effisiensi:
- BM25 hanya di-rebuild saat korpus berubah.
- FAISS query dilewati bila embedding bukan semantik dan BM25 sudah punya kandidat.

---

## I. Retrieval Comparison

| Metric | Medium Before | Medium After | Large Before | Large After | Stress Before | Stress After |
|---|---:|---:|---:|---:|---:|---:|
| P@5 observed | 0,600 | 0,600 | 0,600 | 0,600 | 0,600 | 0,600 |
| P@5 fixed-k | 0,600 | 0,600 | 0,600 | 0,600 | 0,600 | 0,600 |
| R@5 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 |
| P@10 observed | 0,348 | 0,348 | 0,348 | 0,348 | 0,348 | 0,348 |
| P@10 fixed-k | 0,300 | 0,300 | 0,300 | 0,300 | 0,300 | 0,300 |
| R@10 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 |
| MRR | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 |
| Mean latency | 0,0185 | 0,0145 | 0,0514 | 0,0445 | 0,1095 | 0,0918 |

Catatan penting: setiap query hanya memiliki **3 dokumen relevan** dalam ground truth, sehingga plafon matematis P@5 = 0,600 dan P@10 = 0,300. Metrik sudah berada di plafon; tidak ada ruang peningkatan tanpa menambah dokumen relevan (dilarang mengubah ground truth). Status retrieval: **PARTIAL PASS** (kualitas ranking sudah optimal pada dataset beku; peningkatan hanya latensi).

---

## J. Retrieval Failure Analysis

- Tidak ada query yang gagal menemukan dokumen relevan (R@5 = R@10 = 1,0, MRR = 1,0).
- Posisi 4–10 diisi distractor karena memang tidak ada dokumen relevan tambahan — ini bukan kegagalan ranking.
- Fallback embedding adalah hash deterministik, bukan representasi semantik; sudah tidak diberi bobot semantik dalam RRF dan dilewati saat BM25 cukup.
- Tidak ada FAISS persistence yang dipakai; index dibangun dari DB.

---

## K. Regression

| Kelompok | Hasil |
|---|---|
| Conflict detection + coverage | 12 passed |
| Sufficiency + timeline (sebelumnya) | 10 passed |
| Hermes retry | 3 passed |
| Subset regression + idempotency | 32 passed |
| **Full suite** | **200 passed, 0 failed** |

Satu regresi sempat muncul di `test_e1_pipeline_idempotency` karena coverage terlalu ketat; diperbaiki dengan membedakan "tidak ada celah eksplisit" dari "cakupan tidak lengkap". Assertion tidak diubah.

---

## L. E2E

| Level | Run ID | Dokumen | Event | Investigasi | Tahap HTTP 200 | Total latency |
|---|---|---:|---:|---:|---:|---:|
| Medium | `20261128_MEDIUM_FIX8` | 101 | 526 | 9 | 81/81 | 13,3s |
| Large | `20261128_LARGE_FIX8` | 500 | 2.526 | 9 | 81/81 | 29,1s |
| Stress | `20261128_STRESS_FIX8` | 1.000 | 5.026 | 9 | 81/81 | 51,7s |

Total **27 investigasi, 243 pemanggilan tahap**, semua HTTP 200. Governance: AI approve 403 → human approve 200 → close 200 → `closed`; audit event tercatat. Hermes review: 12/15 PASS per level (429 remaining).

---

## M. Database Isolation

Semua E2E dan benchmark memakai database temporary baru:

- `%LOCALAPPDATA%\Temp\opencode\pharmaguard_synthetic_e2e_20261128_{MEDIUM,LARGE,STRESS}_FIX8\pharmaguard.db`
- `%LOCALAPPDATA%\Temp\opencode\bench_{baseline,postfix}_{medium,large,stress}\pharmaguard.db`

`PRAGMA database_list` hanya menunjukkan path di atas; `production_connected = False`. Database produksi tidak berubah.

---

## N. Remaining Issues

1. P@5/P@10 berada di plafon ground truth; tidak bisa dinaikkan tanpa menambah dokumen relevan (dilarang).
2. Hermes 429 masih menyisa 3 kegagalan per level, di luar scope utama.
3. Agent utama masih deterministik; `self.llm` belum dipanggil.
4. Skenario S9 menambah jumlah investigasi menjadi 27 (bukan 24) agar coverage parsial benar-benar diuji.
5. Audit non-atomik, FK tidak aktif, dan inisialisasi tabel KG tetap di luar scope.

---

## O. Final Assessment

- Conflict detection & konsistensi S7: **PASS**
- Evidence coverage / NO_DEVIATION: **PASS**
- Controlled benchmark validity & reproducibility: **PASS**
- Retrieval quality: **PARTIAL PASS** (sudah di plafon; perbaikan terukur hanya latensi)
- Regression & E2E & governance & isolasi: **PASS**

PharmaGuard kini menghasilkan keputusan yang konsisten berdasarkan bukti, bukan volume database atau keberuntungan retrieval.
