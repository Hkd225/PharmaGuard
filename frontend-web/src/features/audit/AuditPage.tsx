import * as React from "react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, EmptyState, JsonView, PageHeader, Select, Skeleton, TechnicalDetails } from "@/components/ui/primitives";
import { Alert } from "@/components/ui/primitives";
import { useAudit, useInvestigations } from "@/hooks/queries";
import { useAuth } from "@/lib/auth/AuthProvider";
import { formatEpoch, shortId } from "@/lib/utils";

export function AuditPage() {
  const { role } = useAuth();
  const investigations = useInvestigations();
  const [selected, setSelected] = React.useState<string | null>(null);
  const audit = useAudit(selected ?? undefined);
  const [detailId, setDetailId] = React.useState<string | null>(null);

  return (
    <div>
      <PageHeader
        title="Audit Trail"
        description="Riwayat tindakan yang tercatat sistem, dengan verifikasi rantai hash. Audit hanya dapat dibaca role dengan izin view_audit_log."
      />
      <div className="mb-4 max-w-md">
        <Select value={selected ?? ""} onChange={(e) => setSelected(e.target.value || null)} aria-label="Pilih investigasi untuk audit">
          <option value="">Pilih investigasi...</option>
          {(investigations.data ?? []).map((i) => (
            <option key={i.investigation_id} value={i.investigation_id}>
              {i.investigation_id} - {i.title}
            </option>
          ))}
        </Select>
      </div>

      {!selected ? (
        <EmptyState title="Pilih investigasi" description="Audit ditampilkan per investigasi." />
      ) : audit.isLoading ? (
        <Skeleton className="h-40" />
      ) : audit.isError ? (
        <Alert variant="warning" title="Audit tidak dapat dibaca">
          Role Anda saat ini: <strong>{role}</strong>.{" "}
          {audit.error instanceof Error ? audit.error.message : "Akses ditolak."} Gunakan role qa_auditor, qa_reviewer,
          qa_approver, atau it_admin.
        </Alert>
      ) : audit.data ? (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <Badge variant={audit.data.chain_verified ? "success" : "danger"}>
              Hash chain {audit.data.chain_verified ? "VALID" : "TIDAK VALID"}
            </Badge>
            <Badge variant="neutral">{audit.data.count} event investigasi</Badge>
            <Badge variant="neutral">panjang rantai global {audit.data.chain_length}</Badge>
          </div>
          {!audit.data.chain_verified ? (
            <Alert variant="danger" title="Rantai tidak valid">
              <ul className="list-disc pl-4">{audit.data.chain_issues.map((i, n) => <li key={n}>{i}</li>)}</ul>
            </Alert>
          ) : null}
          <Card className="overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[12px]">
                <thead className="bg-canvas text-[11px] uppercase text-ink-2">
                  <tr>
                    <th className="px-3 py-2">Waktu</th>
                    <th className="px-3 py-2">Actor</th>
                    <th className="px-3 py-2">Role</th>
                    <th className="px-3 py-2">Aksi</th>
                    <th className="px-3 py-2">Prev hash</th>
                    <th className="px-3 py-2">Event hash</th>
                    <th className="px-3 py-2" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {audit.data.events.map((e) => (
                    <tr key={e.event_id} className="hover:bg-canvas/60">
                      <td className="whitespace-nowrap px-3 py-2">{formatEpoch(e.timestamp)}</td>
                      <td className="px-3 py-2">{e.actor_id}</td>
                      <td className="px-3 py-2">{e.actor_role ?? e.actor_type}</td>
                      <td className="px-3 py-2">{e.action}</td>
                      <td className="px-3 py-2 font-mono text-[10px]">{shortId(e.previous_hash, 8)}</td>
                      <td className="px-3 py-2 font-mono text-[10px]">{shortId(e.event_hash, 8)}</td>
                      <td className="px-3 py-2">
                        <button className="text-teal hover:underline" onClick={() => setDetailId(e.event_id)}>Detail</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
          {detailId ? (
            <Card>
              <CardContent>
                <div className="flex items-center justify-between">
                  <h3 className="text-[14px] font-semibold">Detail event {detailId}</h3>
                  <button className="text-[12px] text-teal hover:underline" onClick={() => setDetailId(null)}>Tutup</button>
                </div>
                <JsonView value={audit.data.events.find((e) => e.event_id === detailId)} />
              </CardContent>
            </Card>
          ) : null}
          <TechnicalDetails label="Batas perlindungan rantai audit">
            <p className="text-[12px] text-ink-2">{audit.data.note}</p>
          </TechnicalDetails>
        </div>
      ) : null}
    </div>
  );
}
