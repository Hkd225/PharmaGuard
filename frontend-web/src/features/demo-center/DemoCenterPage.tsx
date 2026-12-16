import * as React from "react";
import { Link } from "react-router-dom";
import { Play } from "lucide-react";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Alert, Card, CardContent, PageHeader } from "@/components/ui/primitives";
import { api } from "@/lib/api/endpoints";
import { gateFromOutputs } from "@/lib/constants/labels";
import { STAGE_ORDER } from "@/features/investigations/pipeline";

interface DemoScenario {
  id: string;
  title: string;
  description: string;
  expected: string;
  docs: { name: string; text: string }[];
}

const COVERAGE = " Monitoring complete: full 24h period, all records reviewed.";

export const DEMO_SCENARIOS: DemoScenario[] = [
  {
    id: "DEMO-01",
    title: "Bukti cukup dengan penyimpangan",
    description: "SOP penyimpanan + laporan deviasi dengan pengukuran eksplisit di atas batas.",
    expected: "SUFFICIENT_EVIDENCE",
    docs: [
      { name: "SOP-ENV-001.txt", text: "SOP-ENV-001: storage temperature must remain within 20-25 C. Verify monitoring records before batch release." },
      { name: "DEVIATION-D-001.txt", text: "Deviation report D-001. Sensor T-101 reported 28.4 C at 2026-11-02 10:05:00 during Campaign C42 at EQ-01; batch B-42. Limit is 25.0 C." + COVERAGE },
    ],
  },
  {
    id: "DEMO-02",
    title: "Bukti tidak cukup",
    description: "Catatan deviasi tanpa pengukuran; catatan kalibrasi tidak tersedia.",
    expected: "INSUFFICIENT_EVIDENCE",
    docs: [
      { name: "DEV-NOTE-002.txt", text: "Deviation note: batch B-999 had an unusual temperature reading. Calibration record unavailable. No measured value recorded." },
    ],
  },
  {
    id: "DEMO-03",
    title: "Operasi normal",
    description: "Seluruh pembacaan dalam rentang spesifikasi dan monitoring lengkap.",
    expected: "NO_DEVIATION_DETECTED",
    docs: [
      { name: "LOG-ROOM-001.txt", text: "Temperature monitoring log for WH-01. Sensor T-301 reported 22.0 C at 2026-11-02 09:00:00. Acceptable range 20-25 C." + COVERAGE },
      { name: "SOP-ENV-002.txt", text: "SOP-ENV-002: storage temperature must remain within 20-25 C. Routine verification of monitoring records is required." },
    ],
  },
  {
    id: "DEMO-04",
    title: "Bukti bertentangan",
    description: "Dua sumber melaporkan nilai berbeda untuk sensor dan timestamp yang sama.",
    expected: "INSUFFICIENT_EVIDENCE",
    docs: [
      { name: "SENSOR-A.txt", text: "Sensor T-101 reported 26.1 C at 2026-11-02 10:05:00." },
      { name: "SENSOR-B.txt", text: "Sensor T-101 reported 29.3 C at 2026-11-02 10:05:00. Temperature readings disagree for the same timestamp." },
    ],
  },
];

interface DemoResult {
  invId: string;
  docIds: string[];
  gate?: string;
  match?: boolean;
}

export function DemoCenterPage() {
  const [autoRun, setAutoRun] = React.useState(true);
  const [running, setRunning] = React.useState<string | null>(null);
  const [results, setResults] = React.useState<Record<string, DemoResult>>({});
  const [errors, setErrors] = React.useState<Record<string, string>>({});
  const [log, setLog] = React.useState<string[]>([]);

  async function run(scenario: DemoScenario) {
    setRunning(scenario.id);
    setErrors((prev) => ({ ...prev, [scenario.id]: "" }));
    setLog([]);
    const push = (m: string) => setLog((prev) => [...prev, m]);
    try {
      const docIds: string[] = [];
      for (const doc of scenario.docs) {
        push(`Upload ${doc.name}...`);
        const file = new File([doc.text], doc.name, { type: "text/plain" });
        const created = await api.documents.upload(file);
        docIds.push(created.document_id);
      }
      push("Membuat investigasi...");
      const inv = await api.investigations.create({
        title: `${scenario.id} - ${scenario.title}`,
        description: scenario.description,
        priority: 3,
        document_ids: docIds,
      });
      push("Mengaitkan dokumen...");
      await api.investigations.associate(inv.investigation_id, docIds);
      let gate: string | undefined;
      if (autoRun) {
        for (const stage of STAGE_ORDER) {
          push(`Tahap: ${stage}`);
          await api.investigations.runStage(inv.investigation_id, stage, `${inv.investigation_id}-${stage}`);
        }
        push("Membaca hasil gate...");
        const arts = await api.investigations.artifacts(inv.investigation_id);
        gate = gateFromOutputs(arts.investigation.agent_outputs).decision;
      }
      setResults((prev) => ({
        ...prev,
        [scenario.id]: { invId: inv.investigation_id, docIds, gate, match: gate === scenario.expected },
      }));
      push("Selesai.");
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      setErrors((prev) => ({ ...prev, [scenario.id]: message }));
      push(`GAGAL: ${message}`);
    } finally {
      setRunning(null);
    }
  }

  return (
    <div>
      <PageHeader
        title="Demo Center"
        description="Skenario sintetis untuk latihan dan demonstrasi. Semua dokumen dibuat di browser lalu diunggah lewat API; database demo terisolasi, production tidak dipakai."
      />
      <div className="mb-4 flex items-center gap-3">
        <label className="flex items-center gap-2 text-[13px]">
          <input type="checkbox" className="h-4 w-4 accent-teal" checked={autoRun}
                 onChange={(e) => setAutoRun(e.target.checked)} />
          Jalankan seluruh 9 tahap setelah investigasi dibuat
        </label>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        {DEMO_SCENARIOS.map((sc) => {
          const res = results[sc.id];
          return (
            <Card key={sc.id}>
              <CardContent>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-[15px] font-semibold">{sc.id} · {sc.title}</p>
                    <p className="mt-1 text-[12px] text-ink-2">{sc.description}</p>
                  </div>
                  <Badge variant="neutral">Ekspektasi: {sc.expected}</Badge>
                </div>
                <p className="mt-2 text-[11px] text-ink-2">Dokumen: {sc.docs.map((d) => d.name).join(", ")}</p>
                <Button className="mt-3" size="sm" disabled={running !== null}
                        onClick={() => void run(sc)}>
                  <Play size={13} /> {running === sc.id ? "Menjalankan..." : `Jalankan ${sc.id}`}
                </Button>
                {errors[sc.id] ? (
                  <div className="mt-3"><Alert variant="danger" title="Skenario gagal">{errors[sc.id]}</Alert></div>
                ) : null}
                {res ? (
                  <div data-testid={`demo-result-${sc.id}`} className="mt-3 rounded-md border border-line p-3 text-[12px]">
                    <p>Investigation: <Link className="font-mono text-teal hover:underline" to={`/investigations/${res.invId}`}>{res.invId}</Link></p>
                    <p className="mt-1">Dokumen dibuat: {res.docIds.length}</p>
                    {res.gate ? (
                      <div className="mt-1 flex flex-wrap items-center gap-2">
                        <span>Gate aktual:</span>
                        <StatusBadge status={res.gate} />
                        <Badge variant={res.match ? "success" : "warning"}>
                          {res.match ? "Sesuai ekspektasi" : "Berbeda dari ekspektasi - dicatat sebagai temuan"}
                        </Badge>
                      </div>
                    ) : null}
                  </div>
                ) : null}
              </CardContent>
            </Card>
          );
        })}
      </div>
      {log.length > 0 ? (
        <div className="mt-4 rounded-md border border-line bg-surface p-3 text-[12px]">
          {log.map((l, i) => <p key={i} className="font-mono">{l}</p>)}
        </div>
      ) : null}
      <p className="mt-4 text-[11px] text-ink-2">
        Reset data demo hanya melalui script dengan konfirmasi eksplisit:
        <code className="ml-1 font-mono">scripts\reset_pharmaguard_demo.ps1 -Confirm</code>
      </p>
    </div>
  );
}
