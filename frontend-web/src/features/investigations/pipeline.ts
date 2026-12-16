import type { AgentOutput, Investigation } from "@/lib/api/types";
import type { StageKey } from "@/lib/api/endpoints";

export const STATE_ORDER = [
  "created",
  "document_collection",
  "document_processing",
  "retrieval",
  "historical_analysis",
  "timeline_reconstruction",
  "root_cause_analysis",
  "evidence_verification",
  "capa_recommendation",
  "sop_consistency_check",
  "report_generation",
  "human_review",
  "approved",
  "closed",
];

export const STAGE_META: Record<
  StageKey,
  { status: string; agent: string; description: string }
> = {
  analysis: {
    status: "document_processing",
    agent: "document_analysis_agent",
    description: "Membaca dokumen terkait, mengekstrak waktu, peralatan, batch, dan referensi SOP.",
  },
  retrieval: {
    status: "retrieval",
    agent: "retrieval_stage",
    description: "Mengambil potongan dokumen yang relevan dan mencatatnya sebagai bukti.",
  },
  historical: {
    status: "historical_analysis",
    agent: "historical_investigation_agent",
    description: "Membandingkan dengan kejadian sebelumnya. Kemiripan bukan bukti sebab-akibat.",
  },
  timeline: {
    status: "timeline_reconstruction",
    agent: "timeline_reconstruction_agent",
    description: "Menyusun urutan kejadian dan menandai informasi yang bertentangan.",
  },
  rca: {
    status: "root_cause_analysis",
    agent: "root_cause_analysis_agent",
    description: "Menilai kecukupan bukti lalu menyusun hipotesis kandidat.",
  },
  verify: {
    status: "evidence_verification",
    agent: "verification_stage",
    description: "Memeriksa apakah setiap bukti benar-benar ada dan cocok dengan sumbernya.",
  },
  capa: {
    status: "capa_recommendation",
    agent: "capa_recommendation_agent",
    description: "Menyusun usulan tindakan penahanan, perbaikan, dan pencegahan.",
  },
  sop: {
    status: "sop_consistency_check",
    agent: "sop_consistency_agent",
    description: "Membandingkan usulan dengan SOP yang sudah disetujui.",
  },
  report: {
    status: "report_generation",
    agent: "report_generation_agent",
    description: "Menyusun draf laporan investigasi untuk ditinjau manusia.",
  },
};

export type StageView = "Selesai" | "Siap dijalankan" | "Gagal" | "Belum dijalankan";

export function stageState(
  stage: StageKey,
  inv?: Investigation,
  outputs: AgentOutput[] = [],
): StageView {
  if (!inv) return "Belum dijalankan";
  const meta = STAGE_META[stage];
  const completed = outputs.some((o) => o.agent_id === meta.agent && o.status === "completed");
  if (completed) return "Selesai";
  const current = STATE_ORDER.indexOf(inv.status);
  if (current < 0) return "Belum dijalankan";
  const target = STATE_ORDER.indexOf(meta.status);
  if (target <= current) return "Gagal";
  if (target === current + 1) return "Siap dijalankan";
  return "Belum dijalankan";
}

export const STAGE_ORDER: StageKey[] = [
  "analysis",
  "retrieval",
  "historical",
  "timeline",
  "rca",
  "verify",
  "capa",
  "sop",
  "report",
];
