import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, Upload } from "lucide-react";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Alert,
  Card,
  CardContent,
  EmptyState,
  ErrorPanel,
  Input,
  KeyValue,
  PageHeader,
  Select,
  Skeleton,
  TechnicalDetails,
} from "@/components/ui/primitives";
import { api, queryKeys } from "@/lib/api/endpoints";
import { useDocuments } from "@/hooks/queries";
import { formatEpoch } from "@/lib/utils";

const ALLOWED = [".pdf", ".docx", ".csv", ".txt"];
const MAX_MB = 50;

export function DocumentsPage() {
  const qc = useQueryClient();
  const documents = useDocuments();
  const [file, setFile] = React.useState<File | null>(null);
  const [fileError, setFileError] = React.useState<string | null>(null);
  const [search, setSearch] = React.useState("");
  const [typeFilter, setTypeFilter] = React.useState("all");
  const [statusFilter, setStatusFilter] = React.useState("all");
  const [detailId, setDetailId] = React.useState<string | null>(null);

  const upload = useMutation({
    mutationFn: api.documents.upload,
    onSuccess: () => void qc.invalidateQueries({ queryKey: queryKeys.documents }),
  });
  const approve = useMutation({
    mutationFn: api.documents.approve,
    onSuccess: () => void qc.invalidateQueries({ queryKey: queryKeys.documents }),
  });
  const detail = useQuery({
    queryKey: [...queryKeys.documents, detailId],
    queryFn: () => api.documents.get(detailId!),
    enabled: Boolean(detailId),
  });

  function onSelect(f: File | null) {
    setFile(f);
    setFileError(null);
    upload.reset();
    if (!f) return;
    const ext = `.${f.name.split(".").pop()?.toLowerCase()}`;
    if (!ALLOWED.includes(ext)) setFileError(`Ekstensi ${ext} tidak didukung. Didukung: ${ALLOWED.join(", ")}.`);
    else if (f.size > MAX_MB * 1024 * 1024) setFileError(`Ukuran melebihi batas ${MAX_MB} MB.`);
    else if (f.size === 0) setFileError("File kosong.");
  }

  const list = documents.data ?? [];
  const types = Array.from(new Set(list.map((d) => d.doc_type))).sort();
  const statuses = Array.from(new Set(list.map((d) => d.status))).sort();
  const filtered = list.filter(
    (d) =>
      (!search || `${d.name} ${d.document_id} ${d.title}`.toLowerCase().includes(search.toLowerCase())) &&
      (typeFilter === "all" || d.doc_type === typeFilter) &&
      (statusFilter === "all" || d.status === statusFilter),
  );

  return (
    <div>
      <PageHeader
        title="Dokumen"
        description="Unggah dokumen sumber, kelola versi, dan setujui SOP. Persetujuan versi SOP hanya dapat dilakukan manusia."
      />

      <div className="grid gap-5 xl:grid-cols-[1fr_1.6fr]">
        <Card>
          <CardContent>
            <h2 className="text-[15px] font-semibold">Unggah dokumen</h2>
            <p className="mt-1 text-[12px] text-ink-2">
              Format didukung: {ALLOWED.join(", ")} · maksimal {MAX_MB} MB.
            </p>
            <input
              type="file"
              accept={ALLOWED.join(",")}
              className="mt-3 block w-full text-[13px]"
              aria-label="Pilih dokumen"
              onChange={(e) => onSelect(e.target.files?.[0] ?? null)}
            />
            {file ? (
              <div className="mt-3 rounded-md border border-line p-3 text-[12px]">
                <p className="font-medium">{file.name}</p>
                <p className="text-ink-2">
                  {(file.size / 1024).toFixed(1)} KB · {file.type || "tipe tidak diketahui"}
                </p>
                <p className="mt-1 text-ink-2">
                  Alur: File dipilih → Validasi → Upload → Ingestion → Normalisasi → Klasifikasi → Chunking → Index.
                  Tahap setelah upload dijalankan backend.
                </p>
              </div>
            ) : null}
            {fileError ? <p className="mt-2 text-[12px] text-danger">{fileError}</p> : null}
            <Button
              className="mt-3 w-full"
              disabled={!file || Boolean(fileError) || upload.isPending}
              onClick={() => file && upload.mutate(file)}
            >
              <Upload size={14} /> {upload.isPending ? "Mengunggah..." : "Upload & proses"}
            </Button>
            {upload.isError ? (
              <div className="mt-3">
                <Alert variant="danger" title="Upload gagal">
                  {upload.error instanceof Error ? upload.error.message : "Kesalahan tidak diketahui."}
                </Alert>
              </div>
            ) : null}
            {upload.data ? (
              <div className="mt-3">
                <Alert variant="success" title="Dokumen diterima backend">
                  <KeyValue label="Document ID" value={upload.data.document_id} />
                  <KeyValue label="Tipe" value={upload.data.doc_type} />
                  <KeyValue label="Status" value={upload.data.status} />
                  <KeyValue label="Versi" value={upload.data.versions.map((v) => v.version).join(", ") || "tidak tersedia"} />
                  <p className="mt-1 text-[11px]">
                    Status tersimpan ≠ jumlah chunk/index. Jumlah chunk dan index tidak diekspos API ini.
                  </p>
                </Alert>
              </div>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardContent>
            <div className="flex flex-wrap items-end gap-2">
              <div className="min-w-48 flex-1">
                <Input placeholder="Cari nama atau ID..." value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Cari dokumen" />
              </div>
              <Select className="w-40" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} aria-label="Filter tipe">
                <option value="all">Semua tipe</option>
                {types.map((t) => <option key={t} value={t}>{t}</option>)}
              </Select>
              <Select className="w-40" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} aria-label="Filter status">
                <option value="all">Semua status</option>
                {statuses.map((t) => <option key={t} value={t}>{t}</option>)}
              </Select>
            </div>
            {documents.isError ? <ErrorPanel error={documents.error} onRetry={() => void documents.refetch()} /> : null}
            {documents.isLoading ? (
              <Skeleton className="mt-3 h-40" />
            ) : filtered.length === 0 ? (
              <div className="mt-3"><EmptyState title="Belum ada dokumen" description="Unggah dokumen pertama di panel kiri." /></div>
            ) : (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-[12px]">
                  <thead className="bg-canvas text-[11px] uppercase text-ink-2">
                    <tr>
                      <th className="px-3 py-2">Nama</th>
                      <th className="px-3 py-2">Tipe</th>
                      <th className="px-3 py-2">Status</th>
                      <th className="px-3 py-2">Versi</th>
                      <th className="px-3 py-2">Aksi</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {filtered.map((d) => (
                      <tr key={d.document_id} className="hover:bg-canvas/60">
                        <td className="max-w-[240px] px-3 py-2">
                          <p className="truncate font-medium">{d.name}</p>
                          <p className="font-mono text-[10px] text-ink-2">{d.document_id}</p>
                        </td>
                        <td className="px-3 py-2">{d.doc_type}</td>
                        <td className="px-3 py-2"><StatusBadge status={d.status} /></td>
                        <td className="px-3 py-2">{d.version_count}</td>
                        <td className="px-3 py-2">
                          <button className="text-teal hover:underline" onClick={() => setDetailId(d.document_id)}>
                            Detail
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {detailId ? (
        <Card className="mt-5">
          <CardContent>
            <div className="flex items-center justify-between">
              <h2 className="text-[15px] font-semibold">Detail dokumen <span className="font-mono text-[12px] text-ink-2">{detailId}</span></h2>
              <Button size="sm" variant="ghost" onClick={() => setDetailId(null)}>Tutup</Button>
            </div>
            {detail.isLoading ? <Skeleton className="mt-3 h-24" /> : null}
            {detail.isError ? <ErrorPanel error={detail.error} /> : null}
            {detail.data ? (
              <div className="mt-3">
                <KeyValue label="Judul" value={detail.data.title} />
                <KeyValue label="Nama file" value={detail.data.name} />
                <KeyValue label="Tipe" value={detail.data.doc_type} />
                <KeyValue label="Status" value={detail.data.status} />
                <KeyValue label="Owner role" value={detail.data.owner_role} />
                <KeyValue label="Dibuat" value={formatEpoch(detail.data.created_at)} />
                <div className="mt-3 space-y-2">
                  {detail.data.versions.map((v) => (
                    <div key={v.version} className="rounded-md border border-line p-3 text-[12px]">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="teal">{v.version}</Badge>
                        <StatusBadge status={v.status} />
                        <span className="text-ink-2">disetujui: {v.approved_by ?? "-"}</span>
                      </div>
                      <TechnicalDetails>
                        <KeyValue label="SHA-256" value={v.sha256} />
                        <KeyValue label="Ukuran" value={`${v.byte_size} bytes`} />
                        <KeyValue label="Source path" value={v.source_path} />
                      </TechnicalDetails>
                    </div>
                  ))}
                </div>
                <div className="mt-4 flex items-center gap-3">
                  <Button
                    size="sm"
                    disabled={approve.isPending}
                    onClick={() => approve.mutate(detailId)}
                  >
                    <FileText size={13} /> Setujui versi terbaru (human-only)
                  </Button>
                  {approve.isError ? (
                    <span className="text-[12px] text-danger">
                      {approve.error instanceof Error ? approve.error.message : "Gagal menyetujui."}
                    </span>
                  ) : null}
                  {approve.data ? (
                    <span className="text-[12px] text-success">
                      Disetujui: {approve.data.document_id} {approve.data.version}
                    </span>
                  ) : null}
                </div>
              </div>
            ) : null}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
