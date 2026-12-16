# 1. Intended Use

**Product:** PharmaGuard AI - Evidence-Grounded GMP Deviation Investigation and Decision Support Platform.

**Purpose:** Membantu tim Quality mengumpulkan, menelusuri, memeriksa, dan menghubungkan bukti untuk investigasi penyimpangan GMP, lalu menyusun analisis dan draf laporan yang dapat ditinjau manusia.

**Intended users:** investigator Quality, reviewer, QA approver, auditor, administrator IT (role backend: qa_investigator, qa_reviewer, qa_approver, qa_auditor, it_admin, system).

**Supported deployment:** lokal/single-site pada satu mesin Windows dengan SQLite dan filesystem storage; React SPA disajikan FastAPI di `/app`. Multi-workstation tidak dievaluasi.

**Supported environment:** Python 3.14 (diuji), Node 24 untuk build frontend, browser modern.

**Supported workflow:** upload dokumen -> buat investigasi -> kaitkan dokumen -> 9 tahap analisis -> evidence/timeline/konflik/RCA/CAPA/SOP -> draf laporan -> review manusia -> approve/reject -> close.

**Expected output:** analisis berbasis evidence, hipotesis kandidat, usulan CAPA, draf laporan; export Markdown/PDF/DOCX.

**AI role:** menghasilkan analisis/usulan saja; tidak pernah menyetujui.

**Human decision authority:** keputusan Quality tetap milik manusia berwenang (qa_approver).

**Explicit exclusions:** pengganti QMS resmi, batch release/rejection, otorisasi produksi, keputusan QA otomatis.

**Known limitations:** heuristik dokumen, pairing teks tidak terstruktur dapat abstain, trust boundary audit lokal, IdP/AWS eksternal belum dikonfigurasi, usability & validasi independen belum dilakukan.

**Unsupported use cases:** data pasien asli, dokumen rahasia perusahaan, multi-tenant cloud, penggunaan regulatori tanpa validasi.

**Status:** prototipe sintetis. **Bukan GMP-compliant, bukan regulatory validated, bukan production-approved.**
