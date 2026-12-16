import * as React from "react";
import { Link, useNavigate } from "react-router-dom";
import { Plus, Search } from "lucide-react";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ErrorPanel, Input, PageHeader, Select, Skeleton } from "@/components/ui/primitives";
import { useInvestigations } from "@/hooks/queries";
import { TERMINAL_STATUSES } from "@/lib/constants/labels";
import { formatEpoch, shortId } from "@/lib/utils";

type SortKey = "updated" | "priority" | "status";

export function InvestigationsPage() {
  const navigate = useNavigate();
  const query = useInvestigations();
  const [search, setSearch] = React.useState("");
  const [status, setStatus] = React.useState("all");
  const [sort, setSort] = React.useState<SortKey>("updated");

  const list = query.data ?? [];
  const statuses = Array.from(new Set(list.map((i) => i.status))).sort();
  const filtered = list
    .filter((i) => !search || `${i.title} ${i.investigation_id}`.toLowerCase().includes(search.toLowerCase()))
    .filter((i) => status === "all" || i.status === status)
    .sort((a, b) => {
      if (sort === "priority") return b.priority - a.priority;
      if (sort === "status") return a.status.localeCompare(b.status);
      return b.updated_at - a.updated_at;
    });

  return (
    <div>
      <PageHeader
        title="Investigasi"
        description="Daftar seluruh investigasi pada database yang sedang aktif. Klik satu baris untuk membuka workspace investigasi."
        actions={
          <Button onClick={() => navigate("/investigations/new")}>
            <Plus size={15} /> Buat investigasi
          </Button>
        }
      />

      <div className="mb-4 flex flex-wrap items-end gap-3">
        <div className="relative min-w-56 flex-1">
          <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-2" />
          <Input
            className="pl-8"
            placeholder="Cari judul atau ID investigasi..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label="Cari investigasi"
          />
        </div>
        <div className="w-48">
          <Select aria-label="Filter status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="all">Semua status</option>
            {statuses.map((s) => <option key={s} value={s}>{s}</option>)}
          </Select>
        </div>
        <div className="w-44">
          <Select aria-label="Urutkan" value={sort} onChange={(e) => setSort(e.target.value as SortKey)}>
            <option value="updated">Terbaru diperbarui</option>
            <option value="priority">Prioritas tertinggi</option>
            <option value="status">Status</option>
          </Select>
        </div>
      </div>

      {query.isError ? <ErrorPanel error={query.error} onRetry={() => void query.refetch()} /> : null}
      {query.isLoading ? (
        <Skeleton className="h-64" />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="Belum ada investigasi"
          description="Buat investigasi baru atau jalankan salah satu skenario di Demo Center."
          action={<Button onClick={() => navigate("/investigations/new")}>Buat investigasi</Button>}
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead className="bg-canvas text-[11px] uppercase tracking-wide text-ink-2">
                <tr>
                  <th className="px-4 py-2.5 font-semibold">Referensi</th>
                  <th className="px-4 py-2.5 font-semibold">Judul</th>
                  <th className="px-4 py-2.5 font-semibold">Status</th>
                  <th className="px-4 py-2.5 font-semibold">Prioritas</th>
                  <th className="px-4 py-2.5 font-semibold">Pemilik</th>
                  <th className="px-4 py-2.5 font-semibold">Diperbarui</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {filtered.map((inv) => (
                  <tr key={inv.investigation_id} className="hover:bg-canvas/70">
                    <td className="whitespace-nowrap px-4 py-3">
                      <Link className="font-mono text-[12px] text-teal hover:underline" to={`/investigations/${inv.investigation_id}`}>
                        {shortId(inv.investigation_id)}
                      </Link>
                    </td>
                    <td className="max-w-[380px] px-4 py-3">
                      <Link className="line-clamp-2 font-medium text-ink hover:text-teal" to={`/investigations/${inv.investigation_id}`}>
                        {inv.title}
                      </Link>
                      <span className="text-[11px] text-ink-2">
                        {TERMINAL_STATUSES.has(inv.status) ? "Selesai" : "Berjalan"} · {inv.document_ids.length} dokumen
                      </span>
                    </td>
                    <td className="px-4 py-3"><StatusBadge status={inv.status} /></td>
                    <td className="px-4 py-3 tabular-nums">{inv.priority}</td>
                    <td className="px-4 py-3 text-[12px] text-ink-2">{inv.owner_actor_id ?? "tidak tercatat"}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-[12px] text-ink-2">{formatEpoch(inv.updated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
      <p className="mt-3 text-[11px] text-ink-2">{filtered.length} dari {list.length} investigasi ditampilkan.</p>
    </div>
  );
}
