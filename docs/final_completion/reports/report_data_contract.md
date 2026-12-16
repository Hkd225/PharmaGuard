# Report Data Contract

Canonical model: `ReportPackage` (`src/pharmaguard/reporting/export.py`).

| Field | Source (persisted) | Format |
|---|---|---|
| investigation_id/title/description/status/owner/created/updated | `investigations` | text/epoch |
| gate (decision, missing_information, material_conflicts, reasoning) | agent output `root_cause_hypotheses` | text/list |
| evidence[] | `evidence` (evidence_id, document_id, version, page, section, exact_quote, source_hash, verification_status, timestamp, support, cited_by) | table |
| timeline[] | `timeline_events` | table |
| conflicts[] | `detect_conflicts(timeline, quotes)` | table |
| hypotheses[] | `root_cause_hypotheses` | table |
| capas[] | `capa_recommendations` | table |
| reports[] | `investigation_reports` (content is the stored Markdown) | appendix |
| human_review | investigation review fields | table |
| audit summary | `audit_events` for the investigation | table |
| sop_refs | CAPA `sop_references` | table |
| verification | agent output `verification_result` | table |
| integrity | SHA-256 of the canonical package | manifest |

Rules: only persisted data; unknown values render as "Tidak tersedia"; no invented evidence, page numbers or quotes; unresolved conflicts stay unresolved; DRAFT/AI-proposal labels always present.
