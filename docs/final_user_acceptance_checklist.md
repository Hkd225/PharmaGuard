# Final User Acceptance Checklist

Status: **PROTOCOL READY - HUMAN EVALUATION NOT PERFORMED**
Penguji: belum ada partisipan. Jangan isi hasil sebelum benar-benar dijalankan.

Data sintetis; database demo `%LOCALAPPDATA%\PharmaGuardAI\demo\data`; production tidak dipakai.

## Cara menjalankan
```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_pharmaguard_demo.ps1
# buka http://127.0.0.1:8501
# selesai:
powershell -ExecutionPolicy Bypass -File scripts\stop_pharmaguard_demo.ps1
```

## Task checklist

| # | Tugas | Panduan | Hasil | Waktu | Hambatan/Catatan |
|---:|---|---|---|---|---|
| 1 | Jalankan launcher | `scripts\run_pharmaguard_demo.ps1` | NOT RUN | - | - |
| 2 | Buka dashboard | `http://127.0.0.1:8501` | NOT RUN | - | - |
| 3 | Kenali mode demo sintetis | banner kuning | NOT RUN | - | - |
| 4 | Pilih DEMO-01 | Demo Center | NOT RUN | - | - |
| 5 | Jalankan investigasi | toggle 9 tahap | NOT RUN | - | - |
| 6 | Periksa ingestion dokumen | Dokumen | NOT RUN | - | - |
| 7 | Periksa retrieval | Investigasi → Retrieval | NOT RUN | - | - |
| 8 | Periksa timeline | Timeline | NOT RUN | - | - |
| 9 | Periksa evidence | Bukti | NOT RUN | - | - |
| 10 | Periksa RCA | RCA | NOT RUN | - | - |
| 11 | Periksa CAPA | CAPA | NOT RUN | - | - |
| 12 | Periksa report | Laporan | NOT RUN | - | - |
| 13 | Ajukan human review | Quality Review | NOT RUN | - | - |
| 14 | Gunakan identitas approver berwenang | sidebar role `qa_approver` | NOT RUN | - | - |
| 15 | Approve | Quality Review | NOT RUN | - | - |
| 16 | Periksa audit history | Audit (role `qa_auditor`) | NOT RUN | - | - |
| 17 | Pilih DEMO-02 | Demo Center | NOT RUN | - | - |
| 18 | Pahami insufficient evidence | RCA/missing information | NOT RUN | - | - |
| 19 | Pilih DEMO-03 | Demo Center | NOT RUN | - | - |
| 20 | Pahami no-deviation | RCA | NOT RUN | - | - |
| 21 | Pilih DEMO-04 | Demo Center | NOT RUN | - | - |
| 22 | Pahami conflicting evidence | Konflik/RCA | NOT RUN | - | - |
| 23 | Reset dengan proses resmi (saat diizinkan) | `reset_pharmaguard_demo.ps1 -Confirm` | NOT RUN | - | - |
| 24 | Ulangi tanpa mengubah kode | seluruh alur | NOT RUN | - | - |

## Feedback yang diminta
- Label yang membingungkan.
- Langkah yang tidak jelas.
- Error yang muncul.
- Kesulitan navigasi.
- Pemahaman status evidence / proposed vs approved.

## Kesimpulan
`USABILITY PROTOCOL READY - EVALUATION NOT PERFORMED`. Sistem bisa dinyatakan teknis DEMO-READY sementara evaluasi usability manusia tetap belum dilakukan.
