import type { AgentOutput } from "@/lib/api/types";

export const STATUS_LABEL: Record<string, string> = {
  created: "Dibuat",
  document_collection: "Mengumpulkan dokumen",
  document_processing: "Memproses dokumen",
  retrieval: "Mencari bukti",
  historical_analysis: "Analisis riwayat",
  timeline_reconstruction: "Menyusun kronologi",
  root_cause_analysis: "Analisis akar penyebab",
  evidence_verification: "Verifikasi bukti",
  capa_recommendation: "Rekomendasi tindakan",
  sop_consistency_check: "Pemeriksaan SOP",
  report_generation: "Menyusun laporan",
  human_review: "Pending pemeriksaan manusia",
  approved: "Approved",
  rejected: "Rejected",
  closed: "Closed",
  aborted: "Dibatalkan",
  insufficient_evidence: "Evidence belum mencukupi",
  verification_failed: "Verifikasi gagal",
  needs_more_information: "Perlu informasi tambahan",
};

export const GATE_LABEL: Record<string, string> = {
  SUFFICIENT_EVIDENCE: "Evidence mencukupi untuk dianalisis",
  INSUFFICIENT_EVIDENCE: "Evidence belum mencukupi",
  NO_DEVIATION_DETECTED: "Tidak ditemukan penyimpangan berdasarkan bukti yang tersedia",
};

export const GATE_VARIANT: Record<string, "success" | "warning" | "info"> = {
  SUFFICIENT_EVIDENCE: "success",
  INSUFFICIENT_EVIDENCE: "warning",
  NO_DEVIATION_DETECTED: "info",
};

export const TERMINAL_STATUSES = new Set([
  "approved",
  "rejected",
  "closed",
  "aborted",
  "insufficient_evidence",
  "verification_failed",
  "needs_more_information",
]);

export function statusLabel(status?: string | null): string {
  return STATUS_LABEL[status ?? ""] ?? ((status ?? "").replace(/_/g, " ") || "Tidak diketahui");
}

export function gateFromOutputs(outputs: AgentOutput[]): {
  decision?: string;
  missing: string[];
  conflicts: string[];
  reasoning?: string;
} {
  const rca = [...outputs].reverse().find((o) => o.output_type === "root_cause_hypotheses");
  if (!rca) return { missing: [], conflicts: [] };
  const d = (rca.data ?? {}) as Record<string, unknown>;
  return {
    decision: d.evidence_sufficiency as string | undefined,
    missing: (d.missing_information as string[]) ?? [],
    conflicts: (d.material_conflicts as string[]) ?? [],
    reasoning: d.reasoning as string | undefined,
  };
}

export function lastAgentOutput(outputs: AgentOutput[], agentId: string): AgentOutput | undefined {
  return [...outputs].reverse().find((o) => o.agent_id === agentId);
}
