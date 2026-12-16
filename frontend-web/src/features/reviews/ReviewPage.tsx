import * as React from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Alert,
  Card,
  CardContent,
  EmptyState,
  KeyValue,
  PageHeader,
  Select,
  Skeleton,
} from "@/components/ui/primitives";
import { useAuth } from "@/lib/auth/AuthProvider";
import { api, queryKeys } from "@/lib/api/endpoints";
import { useArtifacts, useConflicts, useInvestigations, usePendingReviews } from "@/hooks/queries";
import { gateFromOutputs, GATE_LABEL, statusLabel } from "@/lib/constants/labels";
import { formatEpoch } from "@/lib/utils";

export function ReviewPage() {
  const { role } = useAuth();
  const qc = useQueryClient();
  const investigations = useInvestigations();
  const pending = usePendingReviews();
  const [selected, setSelected] = React.useState<string | null>(null);
  const [confirmed, setConfirmed] = React.useState(false);
  const [feedback, setFeedback] = React.useState<{ kind: "ok" | "err"; message: string } | null>(null);
  const [busy, setBusy] = React.useState<string | null>(null);
  const artifacts = useArtifacts(selected ?? undefined);
  const conflicts = useConflicts(selected ?? undefined);
  const inv = artifacts.data?.investigation;
  const gate = gateFromOutputs(inv?.agent_outputs ?? []);

  const list = investigations.data ?? [];

  async function action(kind: "submit" | "approve" | "reject" | "close") {
    if (!selected || busy) return;
    setBusy(kind);
    setFeedback(null);
    try {
      if (kind === "submit") await api.investigations.submitReview(selected);
      if (kind === "approve") await api.investigations.approve(selected);
      if (kind === "reject") await api.investigations.reject(selected);
      if (kind === "close") await api.investigations.close(selected);
      await qc.invalidateQueries({ queryKey: queryKeys.investigations });
      await qc.invalidateQueries({ queryKey: queryKeys.pending });
      await qc.invalidateQueries({ queryKey: queryKeys.artifacts(selected) });
      await artifacts.refetch();
      setFeedback({ kind: "ok", message: "Tindakan berhasil dicatat oleh backend." });
      setConfirmed(false);
    } catch (err) {
      setFeedback({ kind: "err", message: err instanceof Error ? err.message : String(err) });
    } finally {
      setBusy(null);
    }
  }

  return (
    <div>
      <PageHeader
        title="Human Review & Approval"
        description={`Antrean review manusia. Role aktif: ${role}. AI/system tidak dapat menyetujui; keputusan hanya untuk manusia berwenang.`}
      />

      <Card className="mb-5">
        <CardContent>
          <h2 className="text-[15px] font-semibold">Antrean review</h2>
          {pending.isLoading ? <Skeleton className="mt-2 h-20" /> : null}
          {(pending.data ?? []).length === 0 ? (
            <p className="mt-2 text-[13px] text-ink-2">Tidak ada investigasi yang menunggu review.</p>
          ) : (
            <div className="mt-2 overflow-x-auto">
              <table className="w-full text-left text-[12px]">
                <thead className="bg-canvas text-[11px] uppercase text-ink-2">
                  <tr><th className="px-3 py-2">ID</th><th className="px-3 py-2">Judul</th><th className="px-3 py-2">Status</th><th className="px-3 py-2">Diminta</th></tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {pending.data!.map((p) => (
                    <tr key={p.investigation_id}>
                      <td className="px-3 py-2 font-mono">{p.investigation_id}</td>
                      <td className="px-3 py-2">{p.title}</td>
                      <td className="px-3 py-2"><StatusBadge status={p.status} /></td>
                      <td className="px-3 py-2">{formatEpoch(p.review_requested_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {list.length === 0 ? (
        <EmptyState title="Belum ada investigasi" />
      ) : (
        <>
          <div className="mb-4 max-w-md">
            <label className="mb-1 block text-[13px] font-medium">Investigasi untuk ditinjau</label>
            <Select aria-label="Investigasi untuk ditinjau" value={selected ?? ""} onChange={(e) => { setSelected(e.target.value || null); setConfirmed(false); setFeedback(null); }}>
              <option value="">Pilih investigasi...</option>
              {list.map((i) => (
                <option key={i.investigation_id} value={i.investigation_id}>
                  {i.investigation_id} - {i.title}
                </option>
              ))}
            </Select>
          </div>

          {selected ? (
            artifacts.isLoading ? <Skeleton className="h-48" /> : artifacts.isError ? (
              <Alert variant="danger" title="Gagal memuat investigasi">
                {artifacts.error instanceof Error ? artifacts.error.message : "Kesalahan tidak diketahui."}
              </Alert>
            ) : inv ? (
              <Card>
                <CardContent className="space-y-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-[16px] font-semibold">{inv.title}</h2>
                    <StatusBadge status={inv.status} />
                    {gate.decision ? <Badge variant="warning">{GATE_LABEL[gate.decision] ?? gate.decision}</Badge> : null}
                  </div>
                  <div className="grid gap-x-8 sm:grid-cols-2">
                    <KeyValue label="ID" value={inv.investigation_id} />
                    <KeyValue label="Pemilik" value={inv.owner_actor_id} />
                    <KeyValue label="Prioritas" value={inv.priority} />
                    <KeyValue label="Status" value={statusLabel(inv.status)} />
                    <KeyValue label="Hipotesis" value={inv.hypothesis_ids.length} />
                    <KeyValue label="CAPA" value={inv.capa_ids.length} />
                    <KeyValue label="Laporan" value={inv.report_id ?? "belum ada"} />
                    <KeyValue label="Konflik material" value={conflicts.data?.unresolved_count ?? "tidak tersedia"} />
                    <KeyValue label="Direview oleh" value={inv.reviewed_by} />
                    <KeyValue label="Ditutup oleh" value={inv.closed_by} />
                  </div>

                  <Alert variant="info" title="Sebelum memutuskan">
                    Pastikan Anda sudah meninjau bukti, konflik, CAPA (masih usulan), dan draf laporan.
                    Approval investigasi tidak otomatis menyetujui CAPA atau menerbitkan laporan.
                  </Alert>

                  {feedback ? (
                    <Alert variant={feedback.kind === "ok" ? "success" : "danger"} title={feedback.kind === "ok" ? "Berhasil" : "Tindakan gagal"}>
                      {feedback.message}
                    </Alert>
                  ) : null}

                  <label className="flex items-center gap-2 text-[13px]">
                    <input type="checkbox" className="h-4 w-4 accent-teal" checked={confirmed}
                           onChange={(e) => setConfirmed(e.target.checked)} />
                    Saya sudah meninjau bukti, konflik, CAPA, dan laporan sebelum memutuskan.
                  </label>

                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" disabled={!confirmed || busy !== null || inv.status !== "report_generation"}
                            onClick={() => void action("submit")}>
                      Ajukan untuk review manusia
                    </Button>
                    <Button size="sm" disabled={!confirmed || busy !== null || inv.status !== "human_review" || role !== "qa_approver"}
                            onClick={() => void action("approve")}>
                      Setujui
                    </Button>
                    <Button size="sm" variant="secondary" disabled={!confirmed || busy !== null || inv.status !== "human_review" || role !== "qa_approver"}
                            onClick={() => void action("reject")}>
                      Tolak
                    </Button>
                    <Button size="sm" variant="secondary" disabled={!confirmed || busy !== null || inv.status !== "approved" || role !== "qa_approver"}
                            onClick={() => void action("close")}>
                      Tutup
                    </Button>
                  </div>
                  <p className="text-[11px] text-ink-2">
                    Tombol aktif hanya pada status yang sesuai. Backend tetap menolak aktor yang tidak berwenang (403).
                  </p>
                </CardContent>
              </Card>
            ) : null
          ) : null}
        </>
      )}
    </div>
  );
}
