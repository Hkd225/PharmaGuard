import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, ClipboardCheck, FileText, FolderSearch, Plus } from "lucide-react";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, EmptyState, ErrorPanel, PageHeader, Skeleton } from "@/components/ui/primitives";
import { useAuth } from "@/lib/auth/AuthProvider";
import { useDocuments, useInvestigations, usePendingReviews } from "@/hooks/queries";
import { statusLabel, TERMINAL_STATUSES } from "@/lib/constants/labels";
import { formatEpoch, shortId } from "@/lib/utils";

function Kpi({ label, value, hint }: { label: string; value: number; hint?: string }) {
  return (
    <Card>
      <CardContent className="py-4">
        <p className="text-[12px] font-medium text-ink-2">{label}</p>
        <p className="mt-1 text-2xl font-semibold tabular-nums text-ink">{value}</p>
        {hint ? <p className="mt-0.5 text-[11px] text-ink-2">{hint}</p> : null}
      </CardContent>
    </Card>
  );
}

export function DashboardPage() {
  const { actorId, role } = useAuth();
  const navigate = useNavigate();
  const investigations = useInvestigations();
  const pending = usePendingReviews();
  const documents = useDocuments();

  const list = investigations.data ?? [];
  const active = list.filter((i) => !TERMINAL_STATUSES.has(i.status));
  const attention = list.filter((i) =>
    ["human_review", "insufficient_evidence", "needs_more_information", "verification_failed"].includes(i.status),
  );
  const recent = [...list].sort((a, b) => b.updated_at - a.updated_at).slice(0, 5);

  return (
    <div>
      <PageHeader
        title="Ringkasan"
        description={`Selamat datang, ${actorId}. Role aktif: ${role}. Semua keputusan penting tetap memerlukan manusia berwenang.`}
        actions={
          <Button onClick={() => navigate("/investigations/new")}>
            <Plus size={15} /> Buat investigasi
          </Button>
        }
      />

      {investigations.isError ? (
        <ErrorPanel error={investigations.error} onRetry={() => void investigations.refetch()} />
      ) : null}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {investigations.isLoading ? (
          Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-24" />)
        ) : (
          <>
            <Kpi label="Investigasi aktif" value={active.length} hint="Belum selesai / belum ditutup" />
            <Kpi label="Menunggu review manusia" value={(pending.data ?? []).length} hint="Perlu keputusan reviewer" />
            <Kpi label="Perlu perhatian" value={attention.length} hint="Bukti kurang / konflik / gagal" />
            <Kpi label="Dokumen tersimpan" value={(documents.data ?? []).length} />
          </>
        )}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1.6fr_1fr]">
        <section className="min-w-0">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-[15px] font-semibold">Perlu perhatian</h2>
            <Link to="/investigations" className="text-[12px] font-medium text-teal hover:underline">
              Lihat semua <ArrowRight size={12} className="inline" />
            </Link>
          </div>
          {attention.length === 0 ? (
            <EmptyState
              title="Tidak ada investigasi yang memerlukan perhatian segera"
              description="Investigasi baru yang menunggu review, bukti kurang, atau gagal akan tampil di sini."
            />
          ) : (
            <div className="divide-y divide-line rounded-lg border border-line bg-surface">
              {attention.map((inv) => (
                <Link
                  key={inv.investigation_id}
                  to={`/investigations/${inv.investigation_id}`}
                  className="flex items-center justify-between gap-3 px-4 py-3 hover:bg-canvas"
                >
                  <div className="min-w-0">
                    <p className="truncate text-[13px] font-medium text-ink">{inv.title}</p>
                    <p className="text-[11px] text-ink-2">
                      {shortId(inv.investigation_id)} · diperbarui {formatEpoch(inv.updated_at)}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <StatusBadge status={inv.status} />
                    <ArrowRight size={14} className="text-ink-2" />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </section>

        <aside className="min-w-0 space-y-3">
          <Card>
            <CardContent>
              <h2 className="text-[15px] font-semibold">Aksi cepat</h2>
              <div className="mt-3 grid gap-2">
                <Button variant="secondary" className="justify-start" onClick={() => navigate("/demo")}>
                  <FolderSearch size={15} /> Buka Demo Center
                </Button>
                <Button variant="secondary" className="justify-start" onClick={() => navigate("/documents")}>
                  <FileText size={15} /> Unggah dokumen
                </Button>
                <Button variant="secondary" className="justify-start" onClick={() => navigate("/review")}>
                  <ClipboardCheck size={15} /> Antrean review
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent>
              <h2 className="text-[15px] font-semibold">Aktivitas terbaru</h2>
              <ul className="mt-3 space-y-2">
                {recent.length === 0 ? (
                  <li className="text-[12px] text-ink-2">Belum ada aktivitas.</li>
                ) : (
                  recent.map((inv) => (
                    <li key={inv.investigation_id} className="flex items-start justify-between gap-2 text-[12px]">
                      <Link to={`/investigations/${inv.investigation_id}`} className="min-w-0 truncate text-ink hover:text-teal">
                        {inv.title}
                      </Link>
                      <Badge variant="neutral">{statusLabel(inv.status)}</Badge>
                    </li>
                  ))
                )}
              </ul>
            </CardContent>
          </Card>
        </aside>
      </div>
    </div>
  );
}
