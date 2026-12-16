import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, queryKeys } from "@/lib/api/endpoints";

export function useMeta() {
  return useQuery({ queryKey: queryKeys.meta, queryFn: api.meta, staleTime: 60_000 });
}

export function useInvestigations() {
  return useQuery({ queryKey: queryKeys.investigations, queryFn: api.investigations.list });
}

export function usePendingReviews() {
  return useQuery({ queryKey: queryKeys.pending, queryFn: api.investigations.pending });
}

export function useArtifacts(investigationId?: string) {
  return useQuery({
    queryKey: queryKeys.artifacts(investigationId ?? ""),
    queryFn: () => api.investigations.artifacts(investigationId!),
    enabled: Boolean(investigationId),
  });
}

export function useEvidence(investigationId?: string) {
  return useQuery({
    queryKey: queryKeys.evidence(investigationId ?? ""),
    queryFn: () => api.evidence.list(investigationId!),
    enabled: Boolean(investigationId),
  });
}

export function useConflicts(investigationId?: string) {
  return useQuery({
    queryKey: queryKeys.conflicts(investigationId ?? ""),
    queryFn: () => api.investigations.conflicts(investigationId!),
    enabled: Boolean(investigationId),
  });
}

export function useAudit(investigationId?: string) {
  return useQuery({
    queryKey: queryKeys.audit(investigationId ?? ""),
    queryFn: () => api.investigations.audit(investigationId!),
    enabled: Boolean(investigationId),
    retry: false,
  });
}

export function useShadows(investigationId?: string) {
  return useQuery({
    queryKey: queryKeys.shadows(investigationId ?? ""),
    queryFn: () => api.investigations.shadows(investigationId!),
    enabled: Boolean(investigationId),
  });
}

export function useDocuments() {
  return useQuery({ queryKey: queryKeys.documents, queryFn: api.documents.list });
}

export function useInvalidateInvestigation() {
  const qc = useQueryClient();
  return (investigationId: string) => {
    void qc.invalidateQueries({ queryKey: queryKeys.artifacts(investigationId) });
    void qc.invalidateQueries({ queryKey: queryKeys.evidence(investigationId) });
    void qc.invalidateQueries({ queryKey: queryKeys.conflicts(investigationId) });
    void qc.invalidateQueries({ queryKey: queryKeys.audit(investigationId) });
    void qc.invalidateQueries({ queryKey: queryKeys.investigations });
    void qc.invalidateQueries({ queryKey: queryKeys.pending });
  };
}

export function useRunStage(investigationId: string) {
  const invalidate = useInvalidateInvestigation();
  return useMutation({
    mutationFn: (stage: Parameters<typeof api.investigations.runStage>[1]) =>
      api.investigations.runStage(investigationId, stage),
    onSuccess: () => invalidate(investigationId),
  });
}
