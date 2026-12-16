"""Canonical investigation report rendering to Markdown data, PDF and DOCX.

One persisted-data model feeds all formats:
  persisted investigation records -> ReportPackage -> PDF / DOCX

No new dependency: PDF via PyMuPDF (already required), DOCX via python-docx.
Citations come from stored Evidence rows only; nothing is invented.
"""
from __future__ import annotations

import hashlib
import html
import io
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from ..agents.conflict import detect_conflicts, unresolved_conflicts
from ..domain.ids import sha256_of
from ..storage.sqlite import (
    get_capa_recommendation,
    get_evidence,
    get_investigation,
    get_root_cause_hypothesis,
    list_audit_events,
    list_evidence,
    list_investigation_reports,
    list_timeline_events,
)

APP_NAME = "PharmaGuard AI"
GENERATOR_VERSION = "report-export/1.0"

LIMITATIONS = [
    "AI output is a proposal; it is not an approved Quality decision.",
    "Evidence is limited to the stored sources of this investigation.",
    "Historical similarity is not proof of causation.",
    "Unresolved conflicts are shown as unresolved, never as resolved.",
    "The audit hash chain is tamper-evident locally; an external anchor is not configured.",
]


@dataclass
class ReportPackage:
    investigation_id: str
    title: str
    description: str
    status: str
    owner: Optional[str]
    created_at: int
    updated_at: int
    generated_at: int
    gate: Dict[str, Any]
    evidence: List[Dict[str, Any]]
    timeline: List[Dict[str, Any]]
    conflicts: List[Dict[str, Any]]
    hypotheses: List[Dict[str, Any]]
    capas: List[Dict[str, Any]]
    reports: List[Dict[str, Any]]
    human_review: Dict[str, Any]
    audit: Dict[str, Any]
    sop_refs: List[Dict[str, Any]] = field(default_factory=list)
    verification: Dict[str, Any] = field(default_factory=dict)
    integrity: Dict[str, Any] = field(default_factory=dict)

    def manifest(self) -> Dict[str, Any]:
        canonical = json.dumps(self.as_dict(include_integrity=False), sort_keys=True, default=str)
        return {
            "generator": GENERATOR_VERSION,
            "content_sha256": sha256_of(canonical),
            "evidence_count": len(self.evidence),
            "timeline_count": len(self.timeline),
            "conflict_count": len(self.conflicts),
            "hypothesis_count": len(self.hypotheses),
            "capa_count": len(self.capas),
            "report_count": len(self.reports),
        }

    def as_dict(self, include_integrity: bool = True) -> Dict[str, Any]:
        data = dict(self.__dict__)
        if include_integrity:
            data["integrity"] = self.manifest()
        return data


def _epoch(value: Optional[int]) -> str:
    if not value:
        return "Tidak tersedia"
    import time

    return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(int(value)))


def _agent_output(inv, output_type: str) -> Optional[Dict[str, Any]]:
    for output in reversed(getattr(inv, "agent_outputs", []) or []):
        if output.output_type == output_type:
            return output.data or {}
    return None


def collect_report_package(session, investigation_id: str) -> ReportPackage:
    """Build the canonical package from persisted records (source of truth)."""
    inv = get_investigation(session, investigation_id)
    if inv is None:
        raise LookupError("Investigation not found")

    evidence = list_evidence(session, investigation_id, limit=2000)
    evidence_rows = [{
        "evidence_id": e.evidence_id,
        "document_id": e.document_id,
        "document_version": e.document_version,
        "page_number": e.page_number,
        "section": e.section,
        "exact_quote": e.exact_quote,
        "source_hash": e.source_hash,
        "verification_status": e.verification_status.value,
        "timestamp": e.timestamp,
        "support": e.support.value if e.support else None,
        "cited_by": list(e.cited_by),
    } for e in evidence]

    timeline = [{
        "event_id": t.event_id,
        "event_time": t.event_time,
        "description": t.description,
        "entity": t.entity,
        "parameter": t.parameter,
        "value": t.value,
        "unit": t.unit,
        "source_ref": t.source_ref,
        "evidence_ids": list(t.evidence_ids),
        "is_conflicting": t.is_conflicting,
    } for t in list_timeline_events(session, investigation_id=investigation_id)]

    findings = detect_conflicts(
        list_timeline_events(session, investigation_id=investigation_id),
        [e.exact_quote for e in evidence],
    )
    unresolved = {id(f) for f in unresolved_conflicts(findings)}
    conflicts = [{
        "entity": f.entity, "parameter": f.parameter, "canonical_unit": f.canonical_unit,
        "event_time": f.event_time, "values": list(f.values), "sources": list(f.sources),
        "resolved": f.resolved, "unresolved": id(f) in unresolved, "reason": f.reason,
    } for f in findings]

    hypotheses = []
    for hid in inv.hypothesis_ids:
        h = get_root_cause_hypothesis(session, hid)
        if h is None:
            continue
        hypotheses.append({
            "hypothesis_id": h.hypothesis_id, "rank": h.rank, "description": h.description,
            "method": h.method.value, "status": h.status.value,
            "confidence": h.confidence_assessment.value,
            "supporting": list(h.supporting_evidence_ids),
            "contradicting": list(h.contradicting_evidence_ids),
            "historical": list(h.historical_incident_ids),
            "missing_information": list(h.missing_information),
        })

    capas = []
    for cid in inv.capa_ids:
        c = get_capa_recommendation(session, cid)
        if c is None:
            continue
        capas.append({
            "capa_id": c.capa_id, "action_type": c.action_type.value,
            "description": c.description, "hypothesis_id": c.hypothesis_id,
            "approval_status": c.approval_status.value,
            "supporting_evidence_ids": list(c.supporting_evidence_ids),
            "expected_outcome": c.expected_outcome,
            "sop_references": [r.model_dump(mode="json") for r in c.sop_references],
        })

    reports = [{
        "report_id": r.report_id, "status": r.status.value, "generated_by": r.generated_by,
        "generated_at": r.generated_at, "content_hash": r.content_hash,
        "approved_by": r.approved_by, "approved_at": r.approved_at, "content": r.content,
    } for r in list_investigation_reports(session, investigation_id=investigation_id)]

    rca = _agent_output(inv, "root_cause_hypotheses") or {}
    gate = {
        "decision": rca.get("evidence_sufficiency"),
        "missing_information": rca.get("missing_information") or [],
        "material_conflicts": rca.get("material_conflicts") or [],
        "reasoning": rca.get("reasoning") or "",
    }
    verification = _agent_output(inv, "verification_result") or {}
    sop_refs: List[Dict[str, Any]] = []
    for capa in capas:
        sop_refs.extend(capa.get("sop_references") or [])

    audit_events = list_audit_events(session, entity_id=investigation_id, limit=100000)
    audit = {
        "event_count": len(audit_events),
        "first": audit_events[0].timestamp if audit_events else None,
        "last": audit_events[-1].timestamp if audit_events else None,
        "actions": sorted({e.action for e in audit_events})[:40],
    }

    package = ReportPackage(
        investigation_id=inv.investigation_id,
        title=inv.title,
        description=inv.description,
        status=inv.status.value,
        owner=inv.owner_actor_id,
        created_at=inv.created_at,
        updated_at=inv.updated_at,
        generated_at=_now(),
        gate=gate,
        evidence=evidence_rows,
        timeline=timeline,
        conflicts=conflicts,
        hypotheses=hypotheses,
        capas=capas,
        reports=reports,
        human_review={
            "review_requested_at": inv.review_requested_at,
            "review_action": inv.review_action.value if inv.review_action else None,
            "reviewed_by": inv.reviewed_by,
            "rejected_by": inv.rejected_by,
            "closed_by": inv.closed_by,
        },
        audit=audit,
        sop_refs=sop_refs,
        verification={
            "verification_id": verification.get("verification_id"),
            "all_passed": verification.get("all_passed"),
            "check_count": len(verification.get("checks") or []),
        },
    )
    package.integrity = package.manifest()
    return package


def _now() -> int:
    import time

    return int(time.time())


# ---------------------------------------------------------------------------
# PDF (PyMuPDF Story -> paginated A4 with stamped footer/page numbers)
# ---------------------------------------------------------------------------

_PDF_CSS = """
@page { size: A4; }
body { font-family: sans-serif; font-size: 9.5pt; color: #192b3c; line-height: 1.35; }
h1 { font-size: 17pt; color: #172b4d; margin: 0 0 2pt 0; }
h2 { font-size: 12pt; color: #0f766e; margin: 12pt 0 4pt 0; border-bottom: 1px solid #e5eaf0; }
h3 { font-size: 10pt; color: #172b4d; margin: 8pt 0 2pt 0; }
p { margin: 2pt 0; }
.meta { color: #64748b; font-size: 8.5pt; }
.tag { display: inline-block; border: 1px solid #b45309; color: #b45309; padding: 1pt 5pt;
       border-radius: 6pt; font-size: 8pt; }
.unavailable { color: #64748b; font-style: italic; }
table { width: 100%; border-collapse: collapse; margin: 4pt 0 8pt 0; font-size: 8pt; }
th { background: #f5f7fa; text-align: left; border: 1px solid #cbd5e1; padding: 3pt; }
td { border: 1px solid #cbd5e1; padding: 3pt; vertical-align: top; }
.quote { font-style: italic; color: #334155; }
.warn { color: #b45309; font-weight: bold; }
.ok { color: #15803d; font-weight: bold; }
"""


def _table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    head = "".join(f"<th>{html.escape(str(h))}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(c if c not in (None, '') else 'Tidak tersedia'))}</td>" for c in row) + "</tr>"
        for row in rows
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def build_report_html(p: ReportPackage) -> str:
    gate = p.gate.get("decision") or "Tidak tersedia"
    gate_class = "ok" if gate == "SUFFICIENT_EVIDENCE" else "warn"
    parts: List[str] = [f"<style>{_PDF_CSS}</style>"]
    parts.append("<h1>PharmaGuard AI - Investigation Report</h1>")
    parts.append(f'<p class="meta">Investigation {html.escape(p.investigation_id)} · '
                 f'status {html.escape(p.status)} · dibuat {_epoch(p.created_at)} · '
                 f'diekspor {_epoch(p.generated_at)}</p>')
    parts.append(f'<p><span class="tag">DRAFT - AI PROPOSAL, NOT AN APPROVED GMP RECORD</span></p>')

    parts.append("<h2>1. Identitas dan Ruang Lingkup</h2>")
    parts.append(_table(["Field", "Nilai"], [
        ["Investigation ID", p.investigation_id],
        ["Judul", p.title],
        ["Pemilik", p.owner or "Tidak tersedia"],
        ["Status", p.status],
        ["Dibuat", _epoch(p.created_at)],
        ["Diperbarui", _epoch(p.updated_at)],
        ["Deskripsi", p.description],
    ]))

    parts.append("<h2>2. Ringkasan Eksekutif</h2>")
    parts.append(f'<p>Investigasi <b>{html.escape(p.title)}</b> berstatus <b>{html.escape(p.status)}</b>. '
                 f'Status kecukupan bukti: <span class="{gate_class}">{html.escape(str(gate))}</span>. '
                 f'Terdapat {len(p.evidence)} evidence, {len(p.timeline)} event kronologi, '
                 f'{len(p.conflicts)} temuan konflik, {len(p.hypotheses)} hipotesis, dan '
                 f'{len(p.capas)} usulan CAPA.</p>')

    parts.append("<h2>3. Kecukupan Bukti dan Keterbatasan</h2>")
    parts.append(_table(["Field", "Nilai"], [
        ["Keputusan gate", gate],
        ["Informasi yang kurang", "; ".join(p.gate.get("missing_information") or []) or "Tidak ada"],
        ["Konflik material", "; ".join(p.gate.get("material_conflicts") or []) or "Tidak ada"],
        ["Alasan teknis", p.gate.get("reasoning") or "Tidak tersedia"],
    ]))
    if gate != "SUFFICIENT_EVIDENCE":
        parts.append('<p class="warn">Gate tidak menyatakan bukti cukup: kesimpulan kausal tidak boleh dianggap final.</p>')

    parts.append("<h2>4. Inventaris Dokumen Sumber</h2>")
    doc_pairs = sorted({(e["document_id"], e["document_version"]) for e in p.evidence})
    if doc_pairs:
        parts.append(_table(["Document ID", "Versi"], [list(x) for x in doc_pairs]))
    else:
        parts.append('<p class="unavailable">Tidak tersedia</p>')

    parts.append("<h2>5. Register Evidence</h2>")
    if p.evidence:
        parts.append(_table(["Evidence ID", "Dokumen / versi", "Status", "Kutipan sumber"], [
            [e["evidence_id"], f'{e["document_id"]} {e["document_version"]}',
             e["verification_status"], (e["exact_quote"] or "")[:280]]
            for e in p.evidence
        ]))
    else:
        parts.append('<p class="unavailable">Tidak tersedia</p>')

    parts.append("<h2>6. Kronologi</h2>")
    if p.timeline:
        parts.append(_table(["Waktu", "Entity", "Parameter", "Nilai", "Unit", "Deskripsi"], [
            [_epoch(t["event_time"]), t["entity"] or "-", t["parameter"] or "-",
             t["value"] if t["value"] is not None else "-", t["unit"] or "-", (t["description"] or "")[:160]]
            for t in p.timeline
        ]))
    else:
        parts.append('<p class="unavailable">Tidak tersedia</p>')

    parts.append("<h2>7. Register Konflik</h2>")
    if p.conflicts:
        parts.append(_table(["Entity", "Parameter", "Waktu", "Nilai", "Sumber", "Status"], [
            [c["entity"] or "-", c["parameter"] or "-", _epoch(c["event_time"]),
             " / ".join(str(v) for v in c["values"]) + f' {c["canonical_unit"]}',
             ", ".join(c["sources"]), "BELUM TERSELESAIKAN" if c["unresolved"] else "Tidak material/terselesaikan"]
            for c in p.conflicts
        ]))
    else:
        parts.append('<p class="unavailable">Tidak ada konflik terdeteksi</p>')

    parts.append("<h2>8. Hipotesis RCA</h2>")
    if p.hypotheses:
        for h in p.hypotheses:
            parts.append(f'<h3>H{h["rank"]} - {html.escape(h["hypothesis_id"])} ({html.escape(h["status"])}, '
                         f'keyakinan {html.escape(h["confidence"])})</h3>')
            parts.append(f'<p>{html.escape(h["description"])}</p>')
            parts.append(_table(["Supporting", "Contradicting", "Historical", "Missing"], [[
                ", ".join(h["supporting"]) or "-", ", ".join(h["contradicting"]) or "-",
                ", ".join(h["historical"]) or "-", "; ".join(h["missing_information"]) or "-",
            ]]))
    else:
        parts.append('<p class="unavailable">Tidak tersedia</p>')

    parts.append("<h2>9. Usulan CAPA</h2>")
    if p.capas:
        parts.append(_table(["CAPA ID", "Tipe", "Status", "Deskripsi", "Hipotesis", "Evidence"], [
            [c["capa_id"], c["action_type"], c["approval_status"], (c["description"] or "")[:120],
             c["hypothesis_id"] or "-", ", ".join(c["supporting_evidence_ids"]) or "-"]
            for c in p.capas
        ]))
    else:
        parts.append('<p class="unavailable">Tidak tersedia</p>')

    parts.append("<h2>10. Referensi SOP</h2>")
    if p.sop_refs:
        parts.append(_table(["SOP", "Versi", "Bagian", "Kebutuhan"], [
            [r.get("sop_document_id", "-"), r.get("sop_version", "-"), r.get("section", "-"),
             (r.get("requirement_text") or "")[:160]] for r in p.sop_refs
        ]))
    else:
        parts.append('<p class="unavailable">Tidak tersedia</p>')

    parts.append("<h2>11. Hasil Verifikasi</h2>")
    parts.append(_table(["Field", "Nilai"], [
        ["Verification ID", p.verification.get("verification_id") or "Tidak tersedia"],
        ["Semua lolos", p.verification.get("all_passed") if p.verification.get("all_passed") is not None else "Tidak tersedia"],
        ["Jumlah check", p.verification.get("check_count") or 0],
    ]))

    parts.append("<h2>12. Status Review Manusia</h2>")
    parts.append(_table(["Field", "Nilai"], [
        ["Diminta review", _epoch(p.human_review.get("review_requested_at"))],
        ["Keputusan", p.human_review.get("review_action") or "Belum ada"],
        ["Direview oleh", p.human_review.get("reviewed_by") or "Belum ada"],
        ["Ditolak oleh", p.human_review.get("rejected_by") or "-"],
        ["Ditutup oleh", p.human_review.get("closed_by") or "-"],
    ]))
    if not p.human_review.get("reviewed_by"):
        parts.append('<p class="warn">Belum ada persetujuan manusia yang sah untuk investigasi ini.</p>')

    parts.append("<h2>13. Ringkasan Audit</h2>")
    parts.append(_table(["Field", "Nilai"], [
        ["Jumlah event audit", p.audit.get("event_count", 0)],
        ["Event pertama", _epoch(p.audit.get("first"))],
        ["Event terakhir", _epoch(p.audit.get("last"))],
        ["Aksi", ", ".join(p.audit.get("actions") or [])[:600]],
    ]))

    parts.append("<h2>14. Laporan Tersimpan</h2>")
    for r in p.reports:
        parts.append(f'<h3>{html.escape(r["report_id"])} - status {html.escape(r["status"])}</h3>')
        for line in (r["content"] or "").splitlines():
            parts.append(f"<p>{html.escape(line)}</p>" if line.strip() else "<p>&nbsp;</p>")
    if not p.reports:
        parts.append('<p class="unavailable">Tidak tersedia</p>')

    parts.append("<h2>15. Keterbatasan yang Diketahui</h2><ul>")
    parts.extend(f"<li>{html.escape(x)}</li>" for x in LIMITATIONS)
    parts.append("</ul>")

    manifest = p.manifest()
    parts.append("<h2>16. Integrity Manifest</h2>")
    parts.append(_table(["Field", "Nilai"], [[k, str(v)] for k, v in manifest.items()]))
    return "".join(parts)


def render_pdf(package: ReportPackage) -> bytes:
    """Real paginated PDF via PyMuPDF Story, with stamped footer and page numbers."""
    import fitz

    html_doc = build_report_html(package)
    story = fitz.Story(html=html_doc, user_css=_PDF_CSS)
    buffer = io.BytesIO()
    writer = fitz.DocumentWriter(buffer)
    page_rect = fitz.paper_rect("a4")
    margin = 42
    content = fitz.Rect(margin, margin, page_rect.width - margin, page_rect.height - margin - 16)
    more = True
    while more:
        device = writer.begin_page(page_rect)
        more, _filled = story.place(content)
        story.draw(device)
        writer.end_page()
    writer.close()
    pdf = fitz.open("pdf", buffer.getvalue())
    total = pdf.page_count
    for index, page in enumerate(pdf, start=1):
        footer = (f"{APP_NAME} · {package.investigation_id} · "
                  f"DRAF, bukan catatan GMP yang disetujui · Halaman {index} dari {total}")
        page.insert_text((margin, page_rect.height - 24), footer, fontsize=7.5,
                         color=(0.39, 0.45, 0.54))
    data = pdf.tobytes()
    pdf.close()
    return data


# ---------------------------------------------------------------------------
# DOCX (python-docx: editable headings, paragraphs, tables, footer page field)
# ---------------------------------------------------------------------------

def _docx_page_field(paragraph) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)


def render_docx(package: ReportPackage) -> bytes:
    """Real editable DOCX built from the same canonical package."""
    from docx import Document as Docx
    from docx.enum.text import WD_BREAK
    from docx.shared import Pt

    doc = Docx()
    doc.add_heading(f"{APP_NAME} - Investigation Report", 0)
    header = doc.add_paragraph()
    header.add_run(
        f"Investigation {package.investigation_id} · status {package.status} · "
        f"dibuat {_epoch(package.created_at)} · diekspor {_epoch(package.generated_at)}"
    ).italic = True
    doc.add_paragraph("DRAFT - AI PROPOSAL, NOT AN APPROVED GMP RECORD")

    def kv_table(rows):
        table = doc.add_table(rows=0, cols=2)
        table.style = "Light Grid Accent 1"
        for key, value in rows:
            cells = table.add_row().cells
            cells[0].text = str(key)
            cells[1].text = str(value if value not in (None, "") else "Tidak tersedia")
        return table

    def grid(headers, rows):
        table = doc.add_table(rows=1, cols=len(headers))
        table.style = "Light Grid Accent 1"
        for i, h in enumerate(headers):
            table.rows[0].cells[i].text = str(h)
        for row in rows:
            cells = table.add_row().cells
            for i, value in enumerate(row):
                cells[i].text = str(value if value not in (None, "") else "Tidak tersedia")
        return table

    gate = package.gate.get("decision") or "Tidak tersedia"

    doc.add_heading("1. Identitas dan Ruang Lingkup", level=1)
    kv_table([["Investigation ID", package.investigation_id], ["Judul", package.title],
              ["Pemilik", package.owner], ["Status", package.status],
              ["Dibuat", _epoch(package.created_at)], ["Diperbarui", _epoch(package.updated_at)],
              ["Deskripsi", package.description]])

    doc.add_heading("2. Ringkasan Eksekutif", level=1)
    doc.add_paragraph(
        f"Investigasi {package.title} berstatus {package.status}. Status kecukupan bukti: {gate}. "
        f"Terdapat {len(package.evidence)} evidence, {len(package.timeline)} event kronologi, "
        f"{len(package.conflicts)} temuan konflik, {len(package.hypotheses)} hipotesis, dan "
        f"{len(package.capas)} usulan CAPA."
    )

    doc.add_heading("3. Kecukupan Bukti dan Keterbatasan", level=1)
    kv_table([["Keputusan gate", gate],
              ["Informasi yang kurang", "; ".join(package.gate.get("missing_information") or [])],
              ["Konflik material", "; ".join(package.gate.get("material_conflicts") or [])],
              ["Alasan teknis", package.gate.get("reasoning")]])
    if gate != "SUFFICIENT_EVIDENCE":
        doc.add_paragraph("Gate tidak menyatakan bukti cukup: kesimpulan kausal tidak boleh dianggap final.")

    doc.add_heading("4. Inventaris Dokumen Sumber", level=1)
    doc_pairs = sorted({(e["document_id"], e["document_version"]) for e in package.evidence})
    if doc_pairs:
        grid(["Document ID", "Versi"], [list(x) for x in doc_pairs])
    else:
        doc.add_paragraph("Tidak tersedia")

    doc.add_heading("5. Register Evidence", level=1)
    if package.evidence:
        grid(["Evidence ID", "Dokumen / versi", "Status", "Kutipan sumber"], [
            [e["evidence_id"], f'{e["document_id"]} {e["document_version"]}',
             e["verification_status"], (e["exact_quote"] or "")[:280]] for e in package.evidence])
    else:
        doc.add_paragraph("Tidak tersedia")

    doc.add_heading("6. Kronologi", level=1)
    if package.timeline:
        grid(["Waktu", "Entity", "Parameter", "Nilai", "Unit", "Deskripsi"], [
            [_epoch(t["event_time"]), t["entity"], t["parameter"], t["value"], t["unit"],
             (t["description"] or "")[:160]] for t in package.timeline])
    else:
        doc.add_paragraph("Tidak tersedia")

    doc.add_heading("7. Register Konflik", level=1)
    if package.conflicts:
        grid(["Entity", "Parameter", "Waktu", "Nilai", "Sumber", "Status"], [
            [c["entity"], c["parameter"], _epoch(c["event_time"]),
             " / ".join(str(v) for v in c["values"]) + f' {c["canonical_unit"]}',
             ", ".join(c["sources"]), "BELUM TERSELESAIKAN" if c["unresolved"] else "Tidak material/terselesaikan"]
            for c in package.conflicts])
    else:
        doc.add_paragraph("Tidak ada konflik terdeteksi")

    doc.add_heading("8. Hipotesis RCA", level=1)
    for h in package.hypotheses:
        doc.add_heading(f'H{h["rank"]} - {h["hypothesis_id"]} ({h["status"]}, keyakinan {h["confidence"]})', level=2)
        doc.add_paragraph(h["description"])
        grid(["Supporting", "Contradicting", "Historical", "Missing"], [[
            ", ".join(h["supporting"]), ", ".join(h["contradicting"]),
            ", ".join(h["historical"]), "; ".join(h["missing_information"])]])
    if not package.hypotheses:
        doc.add_paragraph("Tidak tersedia")

    doc.add_heading("9. Usulan CAPA", level=1)
    if package.capas:
        grid(["CAPA ID", "Tipe", "Status", "Deskripsi", "Hipotesis", "Evidence"], [
            [c["capa_id"], c["action_type"], c["approval_status"], (c["description"] or "")[:120],
             c["hypothesis_id"], ", ".join(c["supporting_evidence_ids"])] for c in package.capas])
    else:
        doc.add_paragraph("Tidak tersedia")

    doc.add_heading("10. Referensi SOP", level=1)
    if package.sop_refs:
        grid(["SOP", "Versi", "Bagian", "Kebutuhan"], [
            [r.get("sop_document_id"), r.get("sop_version"), r.get("section"),
             (r.get("requirement_text") or "")[:160]] for r in package.sop_refs])
    else:
        doc.add_paragraph("Tidak tersedia")

    doc.add_heading("11. Hasil Verifikasi", level=1)
    kv_table([["Verification ID", package.verification.get("verification_id")],
              ["Semua lolos", package.verification.get("all_passed")],
              ["Jumlah check", package.verification.get("check_count")]])

    doc.add_heading("12. Status Review Manusia", level=1)
    kv_table([["Diminta review", _epoch(package.human_review.get("review_requested_at"))],
              ["Keputusan", package.human_review.get("review_action")],
              ["Direview oleh", package.human_review.get("reviewed_by")],
              ["Ditolak oleh", package.human_review.get("rejected_by")],
              ["Ditutup oleh", package.human_review.get("closed_by")]])
    if not package.human_review.get("reviewed_by"):
        doc.add_paragraph("Belum ada persetujuan manusia yang sah untuk investigasi ini.")

    doc.add_heading("13. Ringkasan Audit", level=1)
    kv_table([["Jumlah event audit", package.audit.get("event_count", 0)],
              ["Event pertama", _epoch(package.audit.get("first"))],
              ["Event terakhir", _epoch(package.audit.get("last"))],
              ["Aksi", ", ".join(package.audit.get("actions") or [])[:600]]])

    doc.add_heading("14. Laporan Tersimpan", level=1)
    for r in package.reports:
        doc.add_heading(f'{r["report_id"]} - status {r["status"]}', level=2)
        for line in (r["content"] or "").splitlines():
            doc.add_paragraph(line)
    if not package.reports:
        doc.add_paragraph("Tidak tersedia")

    doc.add_heading("15. Keterbatasan yang Diketahui", level=1)
    for item in LIMITATIONS:
        doc.add_paragraph(item, style="List Bullet")

    doc.add_heading("16. Integrity Manifest", level=1)
    kv_table([[k, str(v)] for k, v in package.manifest().items()])

    section = doc.sections[0]
    footer = section.footer.paragraphs[0]
    footer.text = (f"{APP_NAME} · {package.investigation_id} · "
                   "DRAF, bukan catatan GMP yang disetujui · Halaman ")
    _docx_page_field(footer)

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
