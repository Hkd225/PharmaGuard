# DOCX Export Specification

- Endpoint: `GET /investigments/{id}/report.docx` (same authorization contract as PDF).
- Renderer: `render_docx()` using python-docx (already a dependency).
- Structure: Word heading hierarchy, native paragraphs, editable Word tables, footer with a PAGE field.
- Content: equivalent substantive sections to the PDF (identity, summary, gate, documents, evidence, timeline, conflicts, RCA, CAPA, SOP, verification, human review, audit, stored reports, limitations, manifest).
- No image-only pages, no renamed Markdown or HTML.
- MIME: `application/vnd.openxmlformats-officedocument.wordprocessingml.document`.
- Tests: `tests/regression/test_report_export.py::test_docx_export_is_real_editable_document` (ZIP/XML + python-docx parse + table check).
- Limitation: page numbers are a Word field populated on open; browser download E2E not performed.
