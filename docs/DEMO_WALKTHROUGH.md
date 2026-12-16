# Demo Walkthrough

Semua data sintetis. Database demo: `%LOCALAPPDATA%\PharmaGuardAI\demo\data` (bukan production).

## Persiapan
```powershell
powershell -ExecutionPolicy Bypass -File scripts\check_pharmaguard_demo.ps1
powershell -ExecutionPolicy Bypass -File scripts\run_pharmaguard_demo.ps1
```
Buka `http://127.0.0.1:8000/app` (dashboard React) dan `http://127.0.0.1:8000/docs` (developer).

---

## Demo singkat (5 menit)

1. **Demo Center** → tunjukkan 4 preset dan banner environment (setiap kartu menampilkan ekspektasi gate).
2. Klik **Jalankan DEMO-01** (toggle 9 tahap aktif).
3. Buka **Investigasi** → tunjukkan pipeline 9/9 dan gate `SUFFICIENT_EVIDENCE`.
4. Buka **RCA** → tunjukkan hipotesis `CANDIDATE` + evidence pendukung; tegaskan bukan kepastian.
5. Buka **CAPA** → tunjukkan semua `PROPOSED`.
6. Buka **Laporan** → tunjukkan watermark `DRAFT - REQUIRES HUMAN REVIEW`.
7. **Quality Review** → submit → role `qa_approver` → setujui → tutup.
8. **Audit** (role `qa_auditor`) → tunjukkan hash chain `VALID`.

Pesan kunci: *AI mengusulkan, manusia memutuskan.*

---

## Demo lengkap (15 menit)

### Bagian 1 - Konteks dan kejujuran sistem (2 menit)
- Jelaskan batas: bukan pengganti investigator, bukan QMS, bukan production.
- Banner: synthetic, temporary DB, production TIDAK terhubung.

### Bagian 2 - Bukti cukup (4 menit)
- DEMO-01 → pipeline → gate, timeline (T-101 28.4 C), evidence `EV-*`, RCA 3 kandidat, CAPA 9 proposed, report draft.

### Bagian 3 - Bukti tidak cukup (2 menit)
- DEMO-02 → gate `INSUFFICIENT_EVIDENCE`, 0 hipotesis, 0 CAPA, missing information tampil.
- Tegaskan: sistem memilih *tidak menyimpulkan* daripada menebak.

### Bagian 4 - Operasi normal (2 menit)
- DEMO-03 → `NO_DEVIATION_DETECTED`, tidak ada masalah palsu yang dikarang.

### Bagian 5 - Konflik (2 menit)
- DEMO-04 → dua nilai untuk sensor/timestamp sama; konflik terlihat; tidak diselesaikan sembarangan; gate memblokir.

### Bagian 6 - Governance dan audit (2 menit)
- AI approve → 403 (tanpa mutasi).
- Human `qa_approver` approve → 200 → close.
- Audit hash chain; catatan admin rewrite sebagai keterbatasan.

### Bagian 7 - Penutup (1 menit)
- Apa yang belum: OIDC, external checkpoint, semantic penuh, validasi independen.
- Semua 4 demo dapat diulang; reset dengan `reset_pharmaguard_demo.ps1 -Confirm`.

---

## Hasil yang diharapkan
| Demo | Gate | Hipotesis | CAPA |
|---|---|---|---:|
| DEMO-01 | SUFFICIENT_EVIDENCE | kandidat | proposed |
| DEMO-02 | INSUFFICIENT_EVIDENCE | 0 | 0 |
| DEMO-03 | NO_DEVIATION_DETECTED | 0 | 0 |
| DEMO-04 | INSUFFICIENT_EVIDENCE | 0 | 0 |

Jika hasil aktual berbeda, catat sebagai temuan - jangan ubah data atau threshold.

## Apa yang TIDAK dapat ditunjukkan
- Keputusan produksi/batch.
- Approval oleh AI.
- Klaim GMP compliance atau production readiness.
- Validasi independen (belum dilakukan).
