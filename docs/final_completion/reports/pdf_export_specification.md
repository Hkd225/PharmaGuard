# PDF Export Specification

- Endpoint: `GET /investigments/{id}/report.pdf` (auth + ownership; 403 cross-investigation; 404 unknown/no report).
- Renderer: `render_pdf()` in `src/pharmaguard/reporting/export.py`.
- Engine: PyMuPDF Story (HTML/CSS layout), A4, margin 42pt, repeated table headers, automatic pagination.
- Footer on every page: `PharmaGuard AI · <INV-ID> · DRAF, bukan catatan GMP yang disetujui · Halaman X dari Y`.
- Sections 1-16: identity, executive summary, sufficiency, source documents, evidence register, timeline, conflicts, RCA, CAPA, SOP references, verification, human review, audit summary, stored reports, known limitations, integrity manifest.
- Semantics: DRAFT tag, AI proposal vs evidence tables, unresolved conflict label, missing human approval warning.
- MIME: `application/pdf`; Content-Disposition attachment.
- Tests: `tests/regression/test_report_export.py::test_pdf_export_is_real_and_cited` (opens and parses the PDF).
- Limitation: default Latin-script fonts; no configurable branding; browser download E2E not performed.
