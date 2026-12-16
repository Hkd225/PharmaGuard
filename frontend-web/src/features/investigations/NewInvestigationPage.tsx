import * as React from "react";
import { useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { z } from "zod";
import { ArrowLeft, ArrowRight, Check, Plus } from "lucide-react";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Alert,
  Card,
  CardContent,
  Input,
  KeyValue,
  Label,
  PageHeader,
  Select,
  Textarea,
} from "@/components/ui/primitives";
import { api } from "@/lib/api/endpoints";
import { useDocuments } from "@/hooks/queries";

const step1Schema = z.object({
  title: z.string().trim().min(3, "Judul minimal 3 karakter."),
  description: z.string().trim().min(10, "Description deviasi minimal 10 karakter."),
  priority: z.number().int().min(1).max(5),
});

const STEPS = [
  "Informasi penyimpangan",
  "Documents pendukung",
  "Pemeriksaan dokumen",
  "Review informasi",
  "Create investigation",
];

export function NewInvestigationPage() {
  const navigate = useNavigate();
  const documents = useDocuments();
  const [step, setStep] = React.useState(0);
  const [title, setTitle] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [priority, setPriority] = React.useState(3);
  const [batchText, setBatchText] = React.useState("");
  const [equipmentText, setEquipmentText] = React.useState("");
  const [documentIds, setDocumentIds] = React.useState<string[]>([]);
  const [confirmed, setConfirmed] = React.useState(false);
  const [errors, setErrors] = React.useState<string[]>([]);
  const [createdId, setCreatedId] = React.useState<string | null>(null);

  const create = useMutation({
    mutationFn: api.investigations.create,
    onSuccess: (inv) => setCreatedId(inv.investigation_id),
  });

  const docById = React.useMemo(
    () => Object.fromEntries((documents.data ?? []).map((d) => [d.document_id, d])),
    [documents.data],
  );

  function validateStep1(): boolean {
    const parsed = step1Schema.safeParse({ title, description, priority });
    if (!parsed.success) {
      setErrors(parsed.error.issues.map((i) => i.message));
      return false;
    }
    setErrors([]);
    return true;
  }

  function next() {
    if (step === 0 && !validateStep1()) return;
    setStep((s) => Math.min(s + 1, STEPS.length - 1));
  }

  function submit() {
    if (!confirmed || create.isPending || createdId) return;
    create.mutate({
      title: title.trim(),
      description: description.trim(),
      priority,
      document_ids: documentIds,
      batch_ids: batchText.split(",").map((x) => x.trim()).filter(Boolean),
      equipment_ids: equipmentText.split(",").map((x) => x.trim()).filter(Boolean),
    });
  }

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        title="Create investigation baru"
        description="Guided flow: enter information, select documents, check, review, then create."
        actions={
          <Button variant="secondary" size="sm" onClick={() => navigate("/investigations")}>
            <ArrowLeft size={14} /> Kembali
          </Button>
        }
      />

      <ol className="mb-5 flex flex-wrap items-center gap-2" aria-label="Langkah pembuatan investigasi">
        {STEPS.map((label, i) => (
          <React.Fragment key={label}>
            <li className={`flex items-center gap-2 ${i === step ? "text-teal" : i < step ? "text-success" : "text-ink-2"}`}>
              <span className={`flex h-6 w-6 items-center justify-center rounded-full border text-[11px] font-semibold ${i === step ? "border-teal bg-teal-soft" : i < step ? "border-success bg-success-soft" : "border-line"}`}>
                {i < step ? <Check size={12} /> : i + 1}
              </span>
              <span className="hidden text-[12px] font-medium sm:inline">{label}</span>
            </li>
            {i < STEPS.length - 1 ? <li className="h-px min-w-4 flex-1 bg-line" aria-hidden /> : null}
          </React.Fragment>
        ))}
      </ol>

      {errors.length > 0 ? (
        <div className="mb-4">
          <Alert variant="danger" title="Periksa kembali isian">
            <ul className="list-disc pl-4">{errors.map((e) => <li key={e}>{e}</li>)}</ul>
          </Alert>
        </div>
      ) : null}

      {step === 0 ? (
        <Card>
          <CardContent className="space-y-4">
            <div>
              <Label htmlFor="title">Judul investigasi <span className="text-danger">*</span></Label>
              <Input id="title" value={title} onChange={(e) => setTitle(e.target.value)}
                     placeholder="Contoh: Deviasi suhu penyimpanan batch B-42" />
            </div>
            <div>
              <Label htmlFor="desc">Deskripsi deviasi <span className="text-danger">*</span></Label>
              <Textarea id="desc" rows={6} value={description} onChange={(e) => setDescription(e.target.value)}
                        placeholder="Kejadian, waktu, nilai terukur, batas, dampak, informasi lain." />
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <Label htmlFor="priority">Prioritas</Label>
                <Select id="priority" value={priority} onChange={(e) => setPriority(Number(e.target.value))}>
                  {[1, 2, 3, 4, 5].map((n) => (
                    <option key={n} value={n}>{n}{n === 3 ? " - normal" : n === 5 ? " - kritis" : n === 1 ? " - rendah" : ""}</option>
                  ))}
                </Select>
              </div>
              <div>
                <Label htmlFor="batch">Batch ID (opsional)</Label>
                <Input id="batch" value={batchText} onChange={(e) => setBatchText(e.target.value)}
                       placeholder="B-42, B-43" />
              </div>
              <div>
                <Label htmlFor="equipment">Equipment ID (opsional)</Label>
                <Input id="equipment" value={equipmentText} onChange={(e) => setEquipmentText(e.target.value)}
                       placeholder="EQ-01" />
              </div>
            </div>
            <div className="flex justify-end">
              <Button onClick={next}>Lanjut <ArrowRight size={14} /></Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {step === 1 ? (
        <Card>
          <CardContent>
            <Label>Dokumen pendukung (opsional)</Label>
            <p className="mb-3 text-[12px] text-ink-2">
              Select relevant documents already uploaded on the Documents page.
            </p>
            {documents.isError ? (
              <Alert variant="danger" title="Failed to load documents">
                {documents.error instanceof Error ? documents.error.message : "Unknown error."}
              </Alert>
            ) : null}
            <div className="space-y-1">
              {(documents.data ?? []).map((d) => (
                <label key={d.document_id} className="flex cursor-pointer items-center gap-3 rounded-md border border-line px-3 py-2 text-[13px] hover:bg-canvas">
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-teal"
                    checked={documentIds.includes(d.document_id)}
                    onChange={(e) =>
                      setDocumentIds((prev) =>
                        e.target.checked ? [...prev, d.document_id] : prev.filter((x) => x !== d.document_id),
                      )
                    }
                  />
                  <span className="flex-1">{d.title}</span>
                  <Badge variant="neutral">{d.doc_type}</Badge>
                  <Badge variant="neutral">{d.status}</Badge>
                </label>
              ))}
              {(documents.data ?? []).length === 0 && !documents.isLoading ? (
                <p className="text-[13px] text-ink-2">No stored documents yet.</p>
              ) : null}
            </div>
            <div className="mt-4 flex justify-between">
              <Button variant="secondary" onClick={() => setStep(0)}><ArrowLeft size={14} /> Kembali</Button>
              <Button onClick={next}>Lanjut <ArrowRight size={14} /></Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {step === 2 ? (
        <Card>
          <CardContent>
            <Label>Pemeriksaan dokumen</Label>
            <p className="mb-3 text-[12px] text-ink-2">
              Check the metadata of the documents to be linked. Warnings do not block but must be understood.
            </p>
            {documentIds.length === 0 ? (
              <Alert variant="info" title="Tanpa dokumen">
                An investigation can be created without documents, but analysis will be limited. Documents can be linked later from the workspace.
              </Alert>
            ) : (
              <div className="space-y-2">
                {documentIds.map((id) => {
                  const d = docById[id];
                  return (
                    <div key={id} className="rounded-md border border-line p-3 text-[12px]">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-[11px] text-teal">{id}</span>
                        <StatusBadge status={d?.status} />
                        <Badge variant="neutral">{d?.doc_type}</Badge>
                      </div>
                      <p className="mt-1">{d?.title ?? "Document details are not available."}</p>
                      {d && d.status !== "approved" ? (
                        <p className="mt-1 text-warning">
                          This version is not human-approved. The SOP is not authoritative until approved.
                        </p>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            )}
            <div className="mt-4 flex justify-between">
              <Button variant="secondary" onClick={() => setStep(1)}><ArrowLeft size={14} /> Kembali</Button>
              <Button onClick={next}>Lanjut <ArrowRight size={14} /></Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {step === 3 ? (
        <Card>
          <CardContent>
            <h2 className="text-[15px] font-semibold">Review informasi</h2>
            <div className="mt-3 rounded-md border border-line p-4">
              <KeyValue label="Judul" value={title} />
              <KeyValue label="Prioritas" value={priority} />
              <KeyValue label="Batch" value={batchText} />
              <KeyValue label="Equipment" value={equipmentText} />
              <KeyValue label="Documents" value={`${documentIds.length} dipilih`} />
              <KeyValue label="Description" value={description} />
            </div>
            <label className="mt-3 flex items-center gap-2 text-[13px]">
              <input type="checkbox" className="h-4 w-4 accent-teal" checked={confirmed}
                     onChange={(e) => setConfirmed(e.target.checked)} />
              I have checked the data above and understand that AI output is only a proposal.
            </label>
            <div className="mt-4 flex justify-between">
              <Button variant="secondary" onClick={() => setStep(2)}><ArrowLeft size={14} /> Kembali</Button>
              <Button onClick={next} disabled={!confirmed}>Lanjut ke pembuatan <ArrowRight size={14} /></Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {step === 4 ? (
        <Card>
          <CardContent>
            <h2 className="text-[15px] font-semibold">Create investigation</h2>
            <p className="mt-1 text-[12px] text-ink-2">
              The investigation ID is generated by the server, not by the interface.
            </p>
            {create.isError ? (
              <div className="mt-3">
                <Alert variant="danger" title="Pembuatan gagal">
                  {create.error instanceof Error ? create.error.message : "Unknown error."}
                </Alert>
              </div>
            ) : null}
            {createdId ? (
              <div className="mt-3">
                <Alert variant="success" title="Investigations berhasil dibuat">
                  <p>ID dari server: <code className="font-mono font-semibold">{createdId}</code></p>
                  <Button className="mt-2" size="sm" onClick={() => navigate(`/investigations/${createdId}`)}>
                    Buka workspace investigasi
                  </Button>
                </Alert>
              </div>
            ) : (
              <div className="mt-3 flex justify-between">
                <Button variant="secondary" onClick={() => setStep(3)}><ArrowLeft size={14} /> Kembali</Button>
                <Button onClick={submit} disabled={create.isPending}>
                  <Plus size={14} /> {create.isPending ? "Creating..." : "Create investigation"}
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
