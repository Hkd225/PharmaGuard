import * as React from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Info, XCircle } from "lucide-react";
import { Badge, StatusBadge } from "@/components/ui/badge";
import {
  Alert,
  Card,
  CardContent,
  EmptyState,
  JsonView,
  KeyValue,
  TechnicalDetails,
} from "@/components/ui/primitives";
import {
  GATE_LABEL,
  GATE_VARIANT,
  gateFromOutputs,
  lastAgentOutput,
} from "@/lib/constants/labels";
import type {
  CAPARecommendation,
  ConflictReport,
  Evidence,
  Investigation,
  InvestigationReport,
  DocumentSummary,
  RootCauseHypothesis,
  TimelineEvent,
  AgentOutput,
} from "@/lib/api/types";
import { downloadFile } from "@/lib/api/client";
import { downloadText, formatEpoch } from "@/lib/utils";

export function GateCard({ outputs }: { outputs: AgentOutput[] }) {
  const gate = gateFromOutputs(outputs);
  if (!gate.decision) {
    return (
      <Alert variant="info" title="Belum ada penilaian kecukupan bukti">
        Jalankan analisis akar penyebab untuk mendapatkan keputusan gate.
      </Alert>
    );
  }
  const variant = GATE_VARIANT[gate.decision] ?? "info";
  return (
    <div className="space-y-2">
      <Alert
        variant={variant === "success" ? "success" : variant === "warning" ? "warning" : "info"}
        title={`Status bukti: ${GATE_LABEL[gate.decision] ?? gate.decision}`}
      >
        <p>
          {gate.decision === "SUFFICIENT_EVIDENCE"
            ? "Ditemukan indikator penyimpangan yang didukung bukti terukur dan dapat ditelusuri."
            : gate.decision === "NO_DEVIATION_DETECTED"
              ? "Tidak ditemukan penyimpangan berdasarkan bukti yang tersedia dan cakupan monitoring yang diperiksa. Ini bukan jaminan di luar cakupan data."
              : "Sistem sengaja tidak menyimpulkan. Lengkapi bukti yang kurang lalu jalankan ulang analisis."}
        </p>
      </Alert>
      {gate.missing.length > 0 ? (
        <Card>
          <CardContent>
            <p className="text-[13px] font-semibold">Informasi yang masih kurang</p>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-[13px] text-ink-2">
              {gate.missing.map((m, i) => <li key={i}>{m}</li>)}
            </ul>
          </CardContent>
        </Card>
      ) : null}
      {gate.conflicts.length > 0 ? (
        <Alert variant="danger" title="Konflik material">
          <ul className="list-disc space-y-1 pl-4">
            {gate.conflicts.map((c, i) => <li key={i}>{c}</li>)}
          </ul>
        </Alert>
      ) : null}
      {gate.reasoning ? (
        <TechnicalDetails label="Alasan teknis gate">
          <p className="text-[12px] text-ink-2">{gate.reasoning}</p>
        </TechnicalDetails>
      ) : null}
    </div>
  );
}

export function SummaryTab({
  inv,
  outputs,
  evidenceCount,
}: {
  inv: Investigation;
  outputs: AgentOutput[];
  evidenceCount: number;
}) {
  return (
    <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
      <div className="space-y-4">
        <GateCard outputs={outputs} />
        <Card>
          <CardContent>
            <h3 className="text-[15px] font-semibold">Deskripsi penyimpangan</h3>
            <p className="mt-2 whitespace-pre-wrap text-[13px] leading-relaxed text-ink-2">{inv.description}</p>
          </CardContent>
        </Card>
      </div>
      <Card>
        <CardContent>
          <h3 className="text-[15px] font-semibold">Ringkasan data</h3>
          <div className="mt-2">
            <KeyValue label="Status" value={<StatusBadge status={inv.status} />} />
            <KeyValue label="Pemilik" value={inv.owner_actor_id} />
            <KeyValue label="Prioritas" value={inv.priority} />
            <KeyValue label="Dokumen terkait" value={inv.document_ids.length} />
            <KeyValue label="Evidence" value={evidenceCount} />
            <KeyValue label="Hipotesis" value={inv.hypothesis_ids.length} />
            <KeyValue label="CAPA" value={inv.capa_ids.length} />
            <KeyValue label="Laporan" value={inv.report_id ? "tersedia (draf)" : "belum ada"} />
            <KeyValue label="Dibuat" value={formatEpoch(inv.created_at)} />
            <KeyValue label="Diperbarui" value={formatEpoch(inv.updated_at)} />
            <KeyValue label="Batch" value={inv.batch_ids.join(", ")} />
            <KeyValue label="Equipment" value={inv.equipment_ids.join(", ")} />
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

export function DocumentsTab({ inv, documents }: { inv: Investigation; documents: DocumentSummary[] }) {
  const related = documents.filter((d) => inv.document_ids.includes(d.document_id));
  if (related.length === 0) {
    return (
      <EmptyState
        title="Belum ada dokumen terkait"
        description="Unggah dokumen dari halaman Dokumen lalu kaitkan ke investigasi ini."
      />
    );
  }
  return (
    <div className="space-y-2">
      {related.map((d) => (
        <Card key={d.document_id}>
          <CardContent className="flex flex-wrap items-center justify-between gap-2 py-3">
            <div>
              <p className="text-[13px] font-medium">{d.title}</p>
              <p className="text-[11px] text-ink-2">
                {d.name} · {d.doc_type} · {d.version_count} versi
              </p>
            </div>
            <div className="flex items-center gap-2">
              <StatusBadge status={d.status} />
              <Link to="/documents" className="text-[12px] font-medium text-teal hover:underline">
                Kelola dokumen
              </Link>
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

export function TimelineTab({ events }: { events: TimelineEvent[] }) {
  if (events.length === 0) {
    return <EmptyState title="Belum ada event kronologi" description="Jalankan tahap penyusunan kronologi." />;
  }
  const sorted = [...events].sort((a, b) => (a.event_time ?? Number.MAX_SAFE_INTEGER) - (b.event_time ?? Number.MAX_SAFE_INTEGER));
  return (
    <ol className="relative space-y-3 border-l border-line pl-5">
      {sorted.map((e) => (
        <li key={e.event_id} className="relative">
          <span className="absolute -left-[26px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-teal bg-surface" />
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[12px] font-semibold text-ink">{formatEpoch(e.event_time)}</span>
            <Badge variant="neutral">{e.event_type.replace(/_/g, " ")}</Badge>
            {e.is_conflicting ? <Badge variant="warning">Konflik</Badge> : null}
          </div>
          <p className="mt-1 text-[13px] text-ink">{e.description}</p>
          <p className="mt-1 text-[11px] text-ink-2">
            Entity: {e.entity ?? "tidak tersedia"} · Parameter: {e.parameter ?? "tidak tersedia"} ·
            Nilai: {e.value ?? "tidak tersedia"} {e.unit ?? ""} · Sumber: {e.source_ref ?? "tidak tersedia"}
          </p>
          <p className="text-[11px] text-ink-2">Evidence: {e.evidence_ids.join(", ") || "tidak ada"}</p>
          <TechnicalDetails>
            <JsonView value={e} />
          </TechnicalDetails>
        </li>
      ))}
    </ol>
  );
}

export function EvidenceTab({ evidence }: { evidence: Evidence[] }) {
  if (evidence.length === 0) {
    return <EmptyState title="Belum ada evidence tersimpan" description="Jalankan tahap pencarian bukti dan analisis." />;
  }
  return (
    <div className="space-y-2">
      {evidence.map((e) => (
        <Card key={e.evidence_id}>
          <CardContent className="py-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-mono text-[12px] font-semibold text-teal">{e.evidence_id}</p>
              <div className="flex items-center gap-2">
                <StatusBadge status={e.verification_status} />
                <Badge variant="neutral">{e.document_id}</Badge>
                <Badge variant="neutral">{e.document_version}</Badge>
              </div>
            </div>
            <blockquote className="mt-2 border-l-2 border-line pl-3 text-[13px] italic text-ink-2">
              {e.exact_quote}
            </blockquote>
            <div className="mt-2 grid gap-x-6 gap-y-0 text-[12px] sm:grid-cols-2">
              <KeyValue label="Halaman" value={e.page_number} />
              <KeyValue label="Support" value={e.support} />
              <KeyValue label="Dikutip hipotesis" value={e.cited_by.join(", ")} />
              <KeyValue label="Metode ekstraksi" value={e.extraction_method} />
            </div>
            <TechnicalDetails label="Detail teknis evidence">
              <KeyValue label="Section" value={e.section} />
              <KeyValue label="Source hash (SHA-256)" value={e.source_hash} />
              <KeyValue label="Source chunk" value="Tidak tersedia pada model Evidence" />
            </TechnicalDetails>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

export function RcaTab({
  hypotheses,
  evidenceById,
}: {
  hypotheses: RootCauseHypothesis[];
  evidenceById: Record<string, Evidence>;
}) {
  if (hypotheses.length === 0) {
    return (
      <EmptyState
        title="Tidak ada hipotesis"
        description="Ini benar bila gate menyatakan bukti belum mencukupi atau tidak ada penyimpangan. Sistem tidak memaksa membuat hipotesis."
      />
    );
  }
  return (
    <div className="space-y-3">
      <Alert variant="info">
        Semua hipotesis adalah <strong>kandidat</strong>, bukan bukti dan bukan keputusan. Historical similarity
        bukan bukti sebab-akibat.
      </Alert>
      {hypotheses.map((h) => {
        const historicalOnly = h.historical_incident_ids.length > 0 && h.supporting_evidence_ids.length === 0;
        return (
          <Card key={h.hypothesis_id}>
            <CardContent>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="teal">H{h.rank}</Badge>
                <StatusBadge status={h.status} />
                <Badge variant="neutral">Keyakinan: {h.confidence_assessment}</Badge>
                <Badge variant="neutral">{h.method.replace(/_/g, " ")}</Badge>
                {historicalOnly ? <Badge variant="info">Konteks historis</Badge> : <Badge variant="warning">Berbasis evidence</Badge>}
              </div>
              <p className="mt-2 text-[14px] font-medium">{h.description}</p>
              <div className="mt-2 grid gap-x-6 text-[12px] sm:grid-cols-2">
                <KeyValue label="Supporting evidence" value={h.supporting_evidence_ids.join(", ")} />
                <KeyValue label="Contradicting evidence" value={h.contradicting_evidence_ids.join(", ")} />
                <KeyValue label="Historical context" value={h.historical_incident_ids.join(", ")} />
              </div>
              {h.assumptions.length > 0 ? (
                <div className="mt-2 text-[12px]">
                  <p className="font-semibold">Asumsi</p>
                  <ul className="list-disc pl-5 text-ink-2">{h.assumptions.map((a, i) => <li key={i}>{a}</li>)}</ul>
                </div>
              ) : null}
              {h.missing_information.length > 0 ? (
                <div className="mt-2 text-[12px]">
                  <p className="font-semibold">Informasi yang kurang</p>
                  <ul className="list-disc pl-5 text-ink-2">{h.missing_information.map((a, i) => <li key={i}>{a}</li>)}</ul>
                </div>
              ) : null}
              {h.reasoning_summary ? <p className="mt-2 text-[12px] text-ink-2">{h.reasoning_summary}</p> : null}
              <div className="mt-2 space-y-1">
                {h.supporting_evidence_ids.map((id) => (
                  <p key={id} className="text-[12px] text-ink-2">
                    <span className="font-mono text-teal">{id}</span>:{" "}
                    {evidenceById[id]?.exact_quote ?? "detail evidence tidak dapat di-resolve"}
                  </p>
                ))}
              </div>
              <TechnicalDetails>
                <JsonView value={h} />
              </TechnicalDetails>
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}

const CAPA_GROUP_LABEL: Record<string, string> = {
  containment: "Penahanan (containment)",
  corrective: "Perbaikan (corrective)",
  preventive: "Pencegahan (preventive)",
};

export function CapaTab({ capas }: { capas: CAPARecommendation[] }) {
  if (capas.length === 0) {
    return (
      <EmptyState
        title="Tidak ada rekomendasi CAPA"
        description="Ini benar bila gate tidak mengizinkan analisis kausal. CAPA tidak dibuat untuk masalah yang belum terbukti."
      />
    );
  }
  const groups = ["containment", "corrective", "preventive"];
  return (
    <div className="space-y-4">
      <Alert variant="info">
        Semua rekomendasi berstatus <strong>PROPOSED</strong> (usulan). Belum disetujui dan bukan CAPA resmi.
      </Alert>
      {groups.map((g) => {
        const items = capas.filter((c) => c.action_type === g);
        if (items.length === 0) return null;
        return (
          <section key={g}>
            <h3 className="mb-2 text-[14px] font-semibold">{CAPA_GROUP_LABEL[g] ?? g} · {items.length}</h3>
            <div className="space-y-2">
              {items.map((c) => (
                <Card key={c.capa_id}>
                  <CardContent className="py-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-[13px] font-medium">{c.description}</p>
                      <StatusBadge status={c.approval_status} />
                    </div>
                    <div className="mt-1 grid gap-x-6 text-[12px] sm:grid-cols-2">
                      <KeyValue label="Hipotesis" value={c.hypothesis_id} />
                      <KeyValue label="Expected outcome" value={c.expected_outcome} />
                      <KeyValue label="Responsible" value={c.responsible_role} />
                      <KeyValue label="Supporting evidence" value={c.supporting_evidence_ids.join(", ")} />
                    </div>
                    <TechnicalDetails label="Detail teknis CAPA">
                      <KeyValue label="Risk considerations" value={c.risk_considerations} />
                      <KeyValue label="Effectiveness check" value={c.effectiveness_check} />
                      <KeyValue label="Verification method" value={c.verification_method} />
                      <JsonView value={c.sop_references} />
                    </TechnicalDetails>
                  </CardContent>
                </Card>
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}

export function SopTab({ outputs }: { outputs: AgentOutput[] }) {
  const sop = lastAgentOutput(outputs, "sop_consistency_agent");
  if (!sop) return <EmptyState title="Belum ada hasil SOP" description="Jalankan tahap pemeriksaan SOP." />;
  const data = sop.data as {
    status?: string;
    sop_references?: Array<Record<string, unknown>>;
    conflicts?: string[];
    checked_actions?: string[];
  };
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <span className="text-[13px] text-ink-2">Status:</span>
        <StatusBadge status={data.status} />
      </div>
      <Alert variant="info">
        Hasil bersifat advisory, bukan sertifikasi kepatuhan. Ketiadaan konflik bukan bukti kepatuhan penuh.
      </Alert>
      {data.conflicts && data.conflicts.length > 0 ? (
        <Alert variant="warning" title="Potensi konflik">
          <ul className="list-disc pl-4">{data.conflicts.map((c, i) => <li key={i}>{c}</li>)}</ul>
        </Alert>
      ) : (
        <Alert variant="success" title="Tidak ada konflik pada teks SOP yang ditemukan" />
      )}
      {(data.sop_references ?? []).length > 0 ? (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[12px]">
              <thead className="bg-canvas text-[11px] uppercase text-ink-2">
                <tr>
                  <th className="px-3 py-2">SOP</th>
                  <th className="px-3 py-2">Versi</th>
                  <th className="px-3 py-2">Bagian</th>
                  <th className="px-3 py-2">Kebutuhan</th>
                  <th className="px-3 py-2">Evidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.sop_references!.map((r, i) => (
                  <tr key={i}>
                    <td className="px-3 py-2 font-mono">{String(r.sop_document_id ?? "-")}</td>
                    <td className="px-3 py-2">{String(r.sop_version ?? "-")}</td>
                    <td className="px-3 py-2">{String(r.section ?? "-")}</td>
                    <td className="max-w-[380px] px-3 py-2">{String(r.requirement_text ?? "").slice(0, 160)}</td>
                    <td className="px-3 py-2 font-mono text-[11px]">{((r.evidence_ids as string[]) ?? []).join(", ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : (
        <EmptyState title="Tidak ada referensi SOP" description="SOP yang sesuai belum ditemukan atau belum ada versi yang disetujui manusia." />
      )}
      <TechnicalDetails>
        <JsonView value={sop.data} />
      </TechnicalDetails>
    </div>
  );
}

function ExportButton({ investigationId, format }: { investigationId: string; format: "pdf" | "docx" }) {
  const [state, setState] = React.useState<"idle" | "loading" | "error">("idle");
  const [error, setError] = React.useState<string | null>(null);
  async function run() {
    setState("loading");
    setError(null);
    try {
      await downloadFile(
        `/investigments/${investigationId}/report.${format}`,
        `pharmaguard-${investigationId}.${format}`,
      );
      setState("idle");
    } catch (err) {
      setState("error");
      setError(err instanceof Error ? err.message : String(err));
    }
  }
  return (
    <span className="inline-flex flex-col">
      <button
        className="rounded-md border border-line px-2 py-1 text-[11px] font-medium text-teal hover:bg-canvas disabled:opacity-50"
        onClick={() => void run()}
        disabled={state === "loading"}
      >
        {state === "loading" ? "Menyiapkan..." : `Unduh ${format.toUpperCase()}`}
      </button>
      {state === "error" ? <span className="mt-1 text-[10px] text-danger">{error}</span> : null}
    </span>
  );
}


export function ReportTab({ reports, investigationId }: { reports: InvestigationReport[]; investigationId: string }) {
  if (reports.length === 0) {
    return <EmptyState title="Belum ada laporan" description="Jalankan tahap penyusunan laporan." />;
  }
  return (
    <div className="space-y-4">
      {reports.map((r) => (
        <Card key={r.report_id}>
          <CardContent>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Badge variant="warning">DRAFT - REQUIRES HUMAN REVIEW</Badge>
                <StatusBadge status={r.status} />
              </div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-[11px] text-ink-2">{r.report_id}</span>
                <button
                  className="rounded-md border border-line px-2 py-1 text-[11px] font-medium text-teal hover:bg-canvas"
                  onClick={() => downloadText(`${r.report_id}.md`, r.content)}
                >
                  Unduh Markdown
                </button>
                <ExportButton investigationId={investigationId} format="pdf" />
                <ExportButton investigationId={investigationId} format="docx" />
              </div>
            </div>
            <article className="prose-sm max-w-none whitespace-pre-wrap rounded-md border border-line bg-canvas/40 p-4 text-[13px] leading-relaxed">
              {r.content}
            </article>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

export function ConflictsTab({
  conflicts,
  outputs,
}: {
  conflicts?: ConflictReport;
  outputs: AgentOutput[];
}) {
  const gate = gateFromOutputs(outputs);
  return (
    <div className="space-y-4">
      <section>
        <h3 className="mb-2 text-[14px] font-semibold">Konflik material</h3>
        {conflicts ? (
          <>
            <div className="mb-2 flex gap-2">
              <Badge variant="neutral">{conflicts.finding_count} temuan</Badge>
              <Badge variant={conflicts.unresolved_count ? "warning" : "success"}>
                {conflicts.unresolved_count} belum terselesaikan
              </Badge>
            </div>
            {conflicts.findings.length === 0 ? (
              <Alert variant="success" title="Tidak ada konflik material" />
            ) : (
              <Card className="overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-[12px]">
                    <thead className="bg-canvas text-[11px] uppercase text-ink-2">
                      <tr>
                        <th className="px-3 py-2">Entity</th>
                        <th className="px-3 py-2">Parameter</th>
                        <th className="px-3 py-2">Waktu</th>
                        <th className="px-3 py-2">Nilai</th>
                        <th className="px-3 py-2">Sumber</th>
                        <th className="px-3 py-2">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line">
                      {conflicts.findings.map((f, i) => (
                        <tr key={i}>
                          <td className="px-3 py-2">{f.entity || "-"}</td>
                          <td className="px-3 py-2">{f.parameter || "-"}</td>
                          <td className="px-3 py-2">{formatEpoch(f.event_time)}</td>
                          <td className="px-3 py-2">{f.values.join(" / ")} {f.canonical_unit}</td>
                          <td className="px-3 py-2 font-mono text-[11px]">{f.sources.join(", ")}</td>
                          <td className="px-3 py-2">
                            {f.material_unresolved ? <Badge variant="warning">Belum terselesaikan</Badge> : <Badge variant="success">Tidak material</Badge>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            )}
            <p className="mt-2 text-[11px] text-ink-2">{conflicts.note}</p>
          </>
        ) : (
          <p className="text-[13px] text-ink-2">Data konflik tidak tersedia.</p>
        )}
      </section>
      <section>
        <h3 className="mb-2 text-[14px] font-semibold">Cakupan bukti (coverage)</h3>
        {gate.missing.length ? (
          <ul className="list-disc space-y-1 pl-5 text-[13px] text-ink-2">
            {gate.missing.map((m, i) => <li key={i}>{m}</li>)}
          </ul>
        ) : (
          <p className="text-[13px] text-ink-2">Tidak ada catatan kekurangan cakupan dari gate.</p>
        )}
      </section>
    </div>
  );
}

export function RetrievalTab({
  outputs,
  evidenceById,
  shadows,
}: {
  outputs: AgentOutput[];
  evidenceById: Record<string, Evidence>;
  shadows?: import("@/lib/api/types").ShadowReport;
}) {
  const retrieval = lastAgentOutput(outputs, "retrieval_stage");
  const ids = ((retrieval?.data ?? {}) as Record<string, unknown>).evidence_ids as string[] | undefined;
  return (
    <div className="space-y-5">
      <section>
        <h3 className="mb-2 text-[14px] font-semibold">Retrieval Results &amp; Provenance</h3>
        <p className="mb-2 text-[12px] text-ink-2">
          Evidence yang diambil tahap retrieval, dipetakan ke dokumen sumbernya.
        </p>
        <Badge variant="neutral">{ids?.length ?? 0} evidence</Badge>
        <div className="mt-2 space-y-1">
          {(ids ?? []).map((eid) => {
            const e = evidenceById[eid];
            return (
              <p key={eid} className="text-[12px]">
                <span className="font-mono text-teal">{eid}</span>{" "}
                {e ? `<- ${e.document_id} ${e.document_version}: ${String(e.exact_quote).slice(0, 90)}`
                   : "(detail evidence tidak ditemukan)"}
              </p>
            );
          })}
          {(ids ?? []).length === 0 ? <p className="text-[12px] text-ink-2">Belum ada hasil retrieval.</p> : null}
        </div>
      </section>
      <section>
        <h3 className="mb-1 text-[14px] font-semibold">LLM Shadow Inspection</h3>
        <Alert variant="warning">
          Eksperimental: output model bahasa di latar belakang. <strong>Bukan</strong> hasil investigasi
          resmi dan tidak pernah mengubah status, RCA, CAPA, approval, atau audit.
        </Alert>
        <div className="mt-2">
          <KeyValue label="Jumlah shadow output" value={shadows?.count ?? "tidak tersedia"} />
        </div>
        {(shadows?.items ?? []).map((item) => (
          <details key={item.shadow_id} className="mt-2 rounded-md border border-line p-3 text-[12px]">
            <summary className="cursor-pointer font-medium">
              {item.agent_name} · {item.model ?? "-"} · grounded={String(item.fully_grounded)}
            </summary>
            <div className="mt-2">
              <KeyValue label="Dipanggil" value={String(item.called)} />
              <KeyValue label="JSON valid" value={String(item.valid_json)} />
              <KeyValue label="Pydantic valid" value={String(item.pydantic_valid)} />
              <KeyValue label="Latency" value={item.latency != null ? `${item.latency}s` : undefined} />
              <JsonView value={item.payload} />
            </div>
          </details>
        ))}
      </section>
    </div>
  );
}

export function HistoryTab({ outputs }: { outputs: AgentOutput[] }) {
  if (outputs.length === 0) return <EmptyState title="Belum ada riwayat analisis" />;
  return (
    <div className="space-y-2">
      {[...outputs].reverse().map((o) => (
        <Card key={o.agent_id + o.executed_at}>
          <CardContent className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="neutral">{o.agent_id}</Badge>
              <StatusBadge status={o.status.toUpperCase()} />
              <span className="text-[11px] text-ink-2">{o.output_type}</span>
            </div>
            <span className="text-[11px] text-ink-2">{formatEpoch(o.executed_at)}</span>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

export function InlineSignal({ kind }: { kind: "ok" | "warn" | "err" | "info" }) {
  const map = {
    ok: <CheckCircle2 size={14} className="text-success" />,
    warn: <AlertTriangle size={14} className="text-warning" />,
    err: <XCircle size={14} className="text-danger" />,
    info: <Info size={14} className="text-info" />,
  };
  return map[kind];
}
