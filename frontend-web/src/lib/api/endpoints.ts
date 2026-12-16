import { jsonBody, multipartBody, request } from "./client";
import type {
  AuditReport,
  ConflictReport,
  DocumentSummary,
  DocumentVersion,
  Evidence,
  Investigation,
  InvestigationArtifacts,
  Meta,
  PharmaDocument,
  ShadowReport,
} from "./types";

export const STAGES = [
  { key: "analysis", path: "/investigments/{id}/run-analysis", title: "Memeriksa dokumen", technical: "Document Processing" },
  { key: "retrieval", path: "/investigments/{id}/run-retrieval", title: "Mencari bukti terkait", technical: "Retrieval" },
  { key: "historical", path: "/investigments/{id}/run-historical", title: "Membandingkan kejadian sebelumnya", technical: "Historical Analysis" },
  { key: "timeline", path: "/investigments/{id}/run-timeline", title: "Menyusun kronologi kejadian", technical: "Timeline Reconstruction" },
  { key: "rca", path: "/investigments/{id}/run-rca", title: "Menganalisis akar penyebab", technical: "Root Cause Analysis" },
  { key: "verify", path: "/investigments/{id}/run-verify", title: "Memverifikasi bukti", technical: "Evidence Verification" },
  { key: "capa", path: "/investigments/{id}/run-capa", title: "Menyusun rekomendasi tindakan", technical: "CAPA Recommendation" },
  { key: "sop", path: "/investigments/{id}/run-sop-consistency", title: "Memeriksa kesesuaian SOP", technical: "SOP Consistency" },
  { key: "report", path: "/investigments/{id}/run-report", title: "Menyusun draf laporan", technical: "Report Generation" },
] as const;

export type StageKey = (typeof STAGES)[number]["key"];

const id = (path: string, investigationId: string) =>
  path.replace("{id}", investigationId);

export const api = {
  meta: () => request<Meta>("/api/v1/meta"),

  investigations: {
    list: () => request<Investigation[]>("/investigments"),
    get: (investigationId: string) =>
      request<Investigation>(`/investigments/${investigationId}`),
    artifacts: (investigationId: string) =>
      request<InvestigationArtifacts>(`/investigments/${investigationId}/artifacts`),
    conflicts: (investigationId: string) =>
      request<ConflictReport>(`/investigments/${investigationId}/conflicts`),
    audit: (investigationId: string) =>
      request<AuditReport>(`/investigments/${investigationId}/audit`),
    shadows: (investigationId: string) =>
      request<ShadowReport>(`/investigments/${investigationId}/llm-shadows`),
    create: (payload: {
      title: string;
      description: string;
      priority: number;
      document_ids: string[];
      equipment_ids?: string[];
      batch_ids?: string[];
    }) => request<Investigation>("/investigments", jsonBody(payload)),
    associate: (investigationId: string, documentIds: string[]) =>
      request<Investigation>(
        `/investigments/${investigationId}/documents`,
        jsonBody({ document_ids: documentIds }),
      ),
    runStage: (investigationId: string, stage: StageKey, idempotencyKey?: string) =>
      request<Investigation>(
        id(STAGES.find((s) => s.key === stage)!.path, investigationId),
        { method: "POST", headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined },
      ),
    submitReview: (investigationId: string) =>
      request<Investigation>(`/investigments/${investigationId}/submit-review`, { method: "POST" }),
    approve: (investigationId: string, idempotencyKey?: string) =>
      request<Investigation>(`/investigments/${investigationId}/approve`, {
        method: "POST",
        headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
      }),
    reject: (investigationId: string, idempotencyKey?: string) =>
      request<Investigation>(`/investigments/${investigationId}/reject`, {
        method: "POST",
        headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
      }),
    close: (investigationId: string, idempotencyKey?: string) =>
      request<Investigation>(`/investigments/${investigationId}/close`, {
        method: "POST",
        headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
      }),
    pending: () => request<Investigation[]>("/investigments/pending-reviews"),
    incomplete: () => request<Investigation[]>("/investigments/incomplete"),
  },

  documents: {
    list: () => request<DocumentSummary[]>("/documents"),
    get: (documentId: string) => request<PharmaDocument>(`/documents/${documentId}`),
    upload: (file: File) => request<PharmaDocument>("/documents", multipartBody(file)),
    approve: (documentId: string) =>
      request<DocumentVersion>(`/documents/${documentId}/approve`, { method: "POST" }),
  },

  evidence: {
    list: (investigationId: string, limit = 2000) =>
      request<Evidence[]>(
        `/evidence?investigation_id=${encodeURIComponent(investigationId)}&limit=${limit}`,
      ),
    exists: (evidenceId: string) =>
      request<{ evidence_id: string; exists: boolean }>(
        `/evidence/exists?evidence_id=${encodeURIComponent(evidenceId)}`,
      ),
  },
};

export const queryKeys = {
  meta: ["meta"] as const,
  investigations: ["investigations"] as const,
  investigation: (id: string) => ["investigations", id] as const,
  artifacts: (id: string) => ["artifacts", id] as const,
  evidence: (id: string) => ["evidence", id] as const,
  conflicts: (id: string) => ["conflicts", id] as const,
  audit: (id: string) => ["audit", id] as const,
  shadows: (id: string) => ["shadows", id] as const,
  documents: ["documents"] as const,
  pending: ["pending-reviews"] as const,
};
