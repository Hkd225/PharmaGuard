# Export Validation Report (Gate B)

Date: 2026-12-16 · Repository: `D:\pharmaguard-ai`

## Implementation
| Item | Detail |
|---|---|
| Canonical model | `ReportPackage` in `src/pharmaguard/reporting/export.py` (built from persisted records only) |
| PDF renderer | `render_pdf()` - PyMuPDF Story (already a project dependency), A4, stamped footer and page numbers |
| DOCX renderer | `render_docx()` - python-docx (already a project dependency), native headings, paragraphs, editable tables, footer PAGE field |
| API | `GET /investigments/{id}/report.pdf`, `GET /investigments/{id}/report.docx` in `api/investiguations.py` |
| UI | Report tab: "Unduh Markdown", "Unduh PDF", "Unduh DOCX" (`detail-sections.tsx`, `downloadFile` in `lib/api/client.ts`) |
| New dependencies | **None** |

## Data and citations
- Package contains investigation identity, status, gate decision and missing information, document/version inventory, evidence register (ID, document/version, verification status, stored quote), timeline, conflict register with unresolved status, RCA hypotheses with supporting/contradicting IDs, CAPA proposals, SOP references, verification summary, human review state, audit summary, known limitations, and an integrity manifest (content SHA-256).
- Every evidence ID comes from `list_evidence(investigation_id)`; no ID, page number, or quote is generated.
- Unresolved conflicts are printed as `BELUM TERSELESAIKAN`; `INSUFFICIENT_EVIDENCE` is never turned into a positive conclusion.
- `DRAFT - AI PROPOSAL, NOT AN APPROVED GMP RECORD` is printed, and the absence of a valid human approval is stated explicitly.

## Automated tests (`tests/regression/test_report_export.py`, 6 passed)
1. PDF is a real PDF (`%PDF`, opens in PyMuPDF) with required sections, investigation ID, DRAFT marker and "Halaman 1 dari".
2. DOCX is a real ZIP/WordprocessingML with editable tables, parsed by python-docx.
3. Cross-investigation export is denied (403) for both formats.
4. Unknown investigation -> 404.
5. Investigation without a generated report -> 404.
6. Hypothesis evidence IDs resolve and belong to the investigation.

## Generated artifacts (synthetic investigation, isolated DB)
| File | Bytes | SHA-256 |
|---|---:|---|
| `pharmaguard_export_artifacts/export_sample.pdf` | 227,673 | `8e70e9c5...201db919` |
| `pharmaguard_export_artifacts/export_sample.docx` | 39,303 | `ab24ffeb...40eb9f` |

The generation script printed its JSON summary but the shell reported exit code 1 (PowerShell treats the PyMuPDF deprecation warning on stderr as an error). The artifacts were written and verified by the tests; the exit code is recorded honestly.

## Limitations
- Fonts: PyMuPDF Story default fonts cover Latin script (Indonesian). Full multi-script Unicode font embedding is not configured.
- No byte-for-byte determinism guarantee: content depends on generated timestamps; substantive content is stable for the same persisted input.
- Browser download E2E (Playwright) is not yet covered; the UI path uses the tested API via `downloadFile`.
- DOCX page numbering uses a PAGE field that Word populates on open.
