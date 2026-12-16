import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ChevronRight, Play, RefreshCw } from "lucide-react";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Alert,
  Card,
  CardContent,
  ErrorPanel,
  KeyValue,
  PageHeader,
  Skeleton,
} from "@/components/ui/primitives";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useAuth } from "@/lib/auth/AuthProvider";
import { api, queryKeys, STAGES, type StageKey } from "@/lib/api/endpoints";
import {
  useArtifacts,
  useAudit,
  useConflicts,
  useDocuments,
  useEvidence,
  useInvalidateInvestigation,
  useRunStage,
  useShadows,
} from "@/hooks/queries";
import { gateFromOutputs, GATE_LABEL, GATE_VARIANT, statusLabel } from "@/lib/constants/labels";
import { formatEpoch, shortId } from "@/lib/utils";
import { STAGE_META, STAGE_ORDER, stageState, type StageView } from "./pipeline";
import {
  CapaTab,
  ConflictsTab,
  DocumentsTab,
  EvidenceTab,
  HistoryTab,
  RcaTab,
  ReportTab,
  RetrievalTab,
  SopTab,
  SummaryTab,
  TimelineTab,
} from "./detail-sections";

const STAGE_BADGE: Record<StageView, { variant: "success" | "info" | "danger" | "neutral"; label: string }> = {
  Selesai: { variant: "success", label: "Selesai" },
  "Siap dijalankan": { variant: "info", label: "Siap dijalankan" },
  Gagal: { variant: "danger", label: "Gagal" },
  "Belum dijalankan": { variant: "neutral", label: "Belum dijalankan" },
};

export function InvestigationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { role } = useAuth();
  const qc = useQueryClient();
  const artifacts = useArtifacts(id);
  const evidence = useEvidence(id);
  const conflicts = useConflicts(id);
  const audit = useAudit(id);
  const shadows = useShadows(id);
  const documents = useDocuments();
  const invalidate = useInvalidateInvestigation();
  const runStage = useRunStage(id ?? "");
  const idemKey = React.useMemo(() => `${id ?? 'inv'}-${crypto.randomUUID()}`, [id]);
  const [decisionError, setDecisionError] = React.useState<string | null>(null);
  const [runAllLog, setRunAllLog] = React.useState<string[]>([]);
  const [runningAll, setRunningAll] = React.useState(false);

  const inv = artifacts.data?.investigation;
  const outputs = React.useMemo(() => inv?.agent_outputs ?? [], [inv]);
  const evidenceList = React.useMemo(() => evidence.data ?? [], [evidence.data]);
  const evidenceById = React.useMemo(
    () => Object.fromEntries(evidenceList.map((e) => [e.evidence_id, e])),
    [evidenceList],
  );
  const gate = gateFromOutputs(outputs);

  async function decision(action: "submit" | "approve" | "reject" | "close") {
    if (!id) return;
    setDecisionError(null);
    try {
      if (action === "submit") await api.investigations.submitReview(id);
      if (action === "approve") await api.investigations.approve(id, idemKey);
      if (action === "reject") await api.investigations.reject(id, idemKey);
      if (action === "close") await api.investigations.close(id, idemKey);
      invalidate(id);
      await qc.invalidateQueries({ queryKey: queryKeys.artifacts(id) });
      await artifacts.refetch();
    } catch (err) {
      setDecisionError(err instanceof Error ? err.message : String(err));
    }
  }

  async function runAll() {
    if (!id) return;
    setRunningAll(true);
    setRunAllLog([]);
    const log = (m: string) => setRunAllLog((prev) => [...prev, m]);
    try {
      let current = artifacts.data;
      for (const stage of STAGE_ORDER) {
        const state = stageState(stage, current?.investigation, current?.investigation.agent_outputs ?? []);
        if (state !== "Siap dijalankan") continue;
        const meta = STAGES.find((s) => s.key === stage)!;
        log(`Menjalankan: ${meta.title}...`);
        try {
          await api.investigations.runStage(id, stage, `${idemKey}-${stage}`);
          log(`Selesai: ${meta.title}`);
        } catch (err) {
          log(`GAGAL pada ${meta.title}: ${err instanceof Error ? err.message : String(err)}`);
          break;
        }
        current = await api.investigations.artifacts(id);
      }
    } finally {
      invalidate(id);
      await qc.invalidateQueries({ queryKey: queryKeys.artifacts(id) });
      await artifacts.refetch();
      setRunningAll(false);
    }
  }

  if (artifacts.isLoading) {
    return (
      <div className="space-y-3">
        <Skeleton className="h-8 w-72" />
        <Skeleton className="h-40" />
        <Skeleton className="h-64" />
      </div>
    );
  }
  if (artifacts.isError) {
    return (
      <div>
        <Link to="/investigations" className="mb-4 inline-flex items-center gap-1 text-[13px] text-teal hover:underline">
          <ArrowLeft size={14} /> Kembali ke daftar
        </Link>
        <ErrorPanel error={artifacts.error} onRetry={() => void artifacts.refetch()} />
      </div>
    );
  }
  if (!inv) return null;

  const currentIndex = STAGE_ORDER.findIndex((s) => stageState(s, inv, outputs) === "Siap dijalankan");
  const nextStage = currentIndex >= 0 ? STAGES.find((s) => s.key === STAGE_ORDER[currentIndex]) : undefined;
  const busy = runStage.isPending || runningAll;

  return (
    <div>
      <Link to="/investigations" className="mb-4 inline-flex items-center gap-1 text-[13px] text-teal hover:underline">
        <ArrowLeft size={14} /> Kembali ke daftar
      </Link>

      <PageHeader
        title={inv.title}
        description={`${shortId(inv.investigation_id, 14)} · Pemilik ${inv.owner_actor_id ?? "tidak tercatat"} · Diperbarui ${formatEpoch(inv.updated_at)}`}
        actions={
          <div className="flex items-center gap-2">
            <StatusBadge status={inv.status} />
            {gate.decision ? (
              <Badge variant={GATE_VARIANT[gate.decision] ?? "neutral"}>
                {GATE_LABEL[gate.decision] ?? gate.decision}
              </Badge>
            ) : null}
            <Button variant="secondary" size="sm" onClick={() => void artifacts.refetch()}>
              <RefreshCw size={13} /> Muat ulang
            </Button>
          </div>
        }
      />

      {decisionError ? <div className="mb-4"><Alert variant="danger" title="Tindakan gagal">{decisionError}</Alert></div> : null}

      {/* Decision panel */}
      <Card className="mb-5">
        <CardContent className="flex flex-wrap items-center justify-between gap-3 py-3">
          <div className="text-[13px]">
            <p className="font-semibold">Keputusan manusia</p>
            <p className="text-[12px] text-ink-2">
              Status: {statusLabel(inv.status)} · Role Anda: {role}. AI/system tidak dapat menyetujui.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {inv.status === "report_generation" ? (
              <Button size="sm" onClick={() => void decision("submit")}>Ajukan untuk review manusia</Button>
            ) : null}
            <Button
              size="sm"
              disabled={inv.status !== "human_review" || role !== "qa_approver"}
              onClick={() => void decision("approve")}
            >
              Setujui
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={inv.status !== "human_review" || role !== "qa_approver"}
              onClick={() => void decision("reject")}
            >
              Tolak
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={inv.status !== "approved" || role !== "qa_approver"}
              onClick={() => void decision("close")}
            >
              Tutup
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Pipeline */}
      <Card className="mb-5">
        <CardContent>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-[15px] font-semibold">Alur analisis 9 tahap</h2>
              <p className="text-[12px] text-ink-2">
                Setiap tahap memakai hasil tahap sebelumnya. Jalankan berurutan atau sekaligus.
              </p>
            </div>
            <div className="flex gap-2">
              {nextStage ? (
                <Button
                  size="sm"
                  disabled={busy}
                  onClick={() => runStage.mutate(nextStage.key)}
                >
                  <Play size={13} /> Jalankan: {nextStage.title}
                </Button>
              ) : null}
              <Button size="sm" variant="secondary" disabled={busy || !nextStage} onClick={() => void runAll()}>
                Jalankan semua tahap tersisa
              </Button>
            </div>
          </div>
          <div className="space-y-1.5">
            {STAGES.map((stage) => {
              const state = stageState(stage.key, inv, outputs);
              const meta = STAGE_META[stage.key];
              const badge = STAGE_BADGE[state];
              const output = [...outputs].reverse().find((o) => o.agent_id === meta.agent);
              return (
                <div
                  key={stage.key}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-line px-3 py-2"
                >
                  <div className="flex min-w-0 items-start gap-3">
                    <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-navy text-[11px] font-semibold text-white">
                      {STAGES.indexOf(stage) + 1}
                    </span>
                    <div className="min-w-0">
                      <p className="text-[13px] font-medium">{stage.title}</p>
                      <p className="text-[11px] text-ink-2">
                        {stage.technical} · {meta.description}
                      </p>
                      {output?.status === "failed" ? (
                        <p className="text-[11px] text-danger">Error: {output.error ?? "tidak diketahui"}</p>
                      ) : null}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant={badge.variant}>{badge.label}</Badge>
                    {state === "Siap dijalankan" ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={busy}
                        onClick={() => runStage.mutate(stage.key as StageKey)}
                      >
                        Jalankan
                      </Button>
                    ) : null}
                  </div>
                </div>
              );
            })}
          </div>
          {runAllLog.length > 0 ? (
            <div className="mt-3 rounded-md border border-line bg-canvas/60 p-3 text-[12px]">
              {runAllLog.map((l, i) => <p key={i}>{l}</p>)}
            </div>
          ) : null}
          {runStage.isError ? (
            <div className="mt-3">
              <Alert variant="danger" title="Tahap gagal">
                {runStage.error instanceof Error ? runStage.error.message : "Terjadi kesalahan."}
              </Alert>
            </div>
          ) : null}
        </CardContent>
      </Card>

      <Tabs defaultValue="ringkasan">
        <TabsList>
          <TabsTrigger value="ringkasan">Ringkasan</TabsTrigger>
          <TabsTrigger value="kronologi">Kronologi</TabsTrigger>
          <TabsTrigger value="bukti">Bukti</TabsTrigger>
          <TabsTrigger value="rca">RCA</TabsTrigger>
          <TabsTrigger value="capa">CAPA</TabsTrigger>
          <TabsTrigger value="sop">SOP</TabsTrigger>
          <TabsTrigger value="laporan">Laporan</TabsTrigger>
          <TabsTrigger value="konflik">Konflik &amp; Coverage</TabsTrigger>
          <TabsTrigger value="retrieval">Retrieval &amp; Shadow</TabsTrigger>
          <TabsTrigger value="dokumen">Dokumen</TabsTrigger>
          <TabsTrigger value="riwayat">Riwayat</TabsTrigger>
        </TabsList>

        <TabsContent value="ringkasan">
          <SummaryTab inv={inv} outputs={outputs} evidenceCount={evidenceList.length} />
        </TabsContent>
        <TabsContent value="kronologi">
          <TimelineTab events={artifacts.data?.timeline_events ?? []} />
        </TabsContent>
        <TabsContent value="bukti">
          <EvidenceTab evidence={evidenceList} />
        </TabsContent>
        <TabsContent value="rca">
          <RcaTab hypotheses={artifacts.data?.hypotheses ?? []} evidenceById={evidenceById} />
        </TabsContent>
        <TabsContent value="capa">
          <CapaTab capas={artifacts.data?.capa_recommendations ?? []} />
        </TabsContent>
        <TabsContent value="sop">
          <SopTab outputs={outputs} />
        </TabsContent>
        <TabsContent value="laporan">
          <ReportTab reports={artifacts.data?.reports ?? []} investigationId={inv.investigation_id} />
        </TabsContent>
        <TabsContent value="konflik">
          <ConflictsTab conflicts={conflicts.data} outputs={outputs} />
        </TabsContent>
        <TabsContent value="retrieval">
          <RetrievalTab outputs={outputs} evidenceById={evidenceById} shadows={shadows.data} />
        </TabsContent>
        <TabsContent value="dokumen">
          <DocumentsTab inv={inv} documents={documents.data ?? []} />
        </TabsContent>
        <TabsContent value="riwayat">
          <HistoryTab outputs={outputs} />
        </TabsContent>
      </Tabs>

      {/* Supplementary transparency panels */}
      <div className="mt-8 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardContent>
            <h3 className="text-[14px] font-semibold">Audit Trail</h3>
            <p className="mt-1 text-[12px] text-ink-2">
              Riwayat tindakan dengan verifikasi rantai hash.
            </p>
            {audit.isError ? (
              <Alert variant="warning" title="Audit tidak dapat dibaca">
                {audit.error instanceof Error ? audit.error.message : "Akses ditolak untuk role ini."}
              </Alert>
            ) : audit.data ? (
              <div className="mt-2">
                <KeyValue label="Event" value={audit.data.count} />
                <KeyValue label="Hash chain" value={audit.data.chain_verified ? "VALID" : "TIDAK VALID"} />
                <KeyValue label="Panjang rantai" value={audit.data.chain_length} />
                <Button size="sm" variant="secondary" className="mt-2" onClick={() => (window.location.href = "/audit")}>
                  Buka halaman Audit <ChevronRight size={13} />
                </Button>
              </div>
            ) : (
              <Skeleton className="mt-2 h-16" />
            )}
          </CardContent>
        </Card>
        <Card>
          <CardContent>
            <h3 className="text-[14px] font-semibold">LLM Shadow Inspection</h3>
            <p className="mt-1 text-[12px] text-ink-2">
              Eksperimental - bukan hasil investigasi resmi dan tidak memengaruhi keputusan operasional.
            </p>
            {shadows.data ? (
              <div className="mt-2">
                <KeyValue label="Shadow outputs" value={shadows.data.count} />
                {shadows.data.items.slice(0, 3).map((item) => (
                  <p key={item.shadow_id} className="mt-1 text-[12px] text-ink-2">
                    {item.agent_name} · {item.model ?? "-"} · grounded={String(item.fully_grounded)}
                  </p>
                ))}
              </div>
            ) : (
              <Skeleton className="mt-2 h-16" />
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
