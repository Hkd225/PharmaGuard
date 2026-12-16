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
        title="Overview"
        description={`Welcome, ${actorId}. Active role: ${role}. All important decisions still require an authorized human.`}
        actions={
          <Button onClick={() => navigate("/investigations/new")}>
            <Plus size={15} /> Create investigation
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
            <Kpi label="Active investigations" value={active.length} hint="Not finished / not closed" />
            <Kpi label="Pending human review" value={(pending.data ?? []).length} hint="Awaiting reviewer decision" />
            <Kpi label="Needs attention" value={attention.length} hint="Insufficient evidence / conflict / failed" />
            <Kpi label="Stored documents" value={(documents.data ?? []).length} />
          </>
        )}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1.6fr_1fr]">
        <section className="min-w-0">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-[15px] font-semibold">Needs attention</h2>
            <Link to="/investigations" className="text-[12px] font-medium text-teal hover:underline">
              View all <ArrowRight size={12} className="inline" />
            </Link>
          </div>
          {attention.length === 0 ? (
            <EmptyState
              title="No investigation needs immediate attention"
              description="New investigations awaiting review, with insufficient evidence, or failed will appear here."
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
              <h2 className="text-[15px] font-semibold">Quick actions</h2>
              <div className="mt-3 grid gap-2">
                <Button variant="secondary" className="justify-start" onClick={() => navigate("/demo")}>
                  <FolderSearch size={15} /> Open Demo Center
                </Button>
                <Button variant="secondary" className="justify-start" onClick={() => navigate("/documents")}>
                  <FileText size={15} /> Upload document
                </Button>
                <Button variant="secondary" className="justify-start" onClick={() => navigate("/review")}>
                  <ClipboardCheck size={15} /> Review queue
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent>
              <h2 className="text-[15px] font-semibold">Recent activity</h2>
              <ul className="mt-3 space-y-2">
                {recent.length === 0 ? (
                  <li className="text-[12px] text-ink-2">No activity yet.</li>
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
