import { Badge } from "@/components/ui/badge";
import { Card, CardContent, KeyValue, PageHeader, Skeleton } from "@/components/ui/primitives";
import { useMeta } from "@/hooks/queries";
import { useAuth } from "@/lib/auth/AuthProvider";

export function SettingsPage() {
  const meta = useMeta();
  const { actorId, role, token } = useAuth();
  const mode = (meta.data?.mode ?? "demo").toLowerCase();
  const dataDir = meta.data?.data_dir ?? "";
  const production = dataDir.replace(/\\/g, "/").toLowerCase().includes("pharmaguard-ai/data");

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title="Pengaturan & Status" description="Konfigurasi aktif dan status koneksi. Tidak ada secret yang ditampilkan." />
      {meta.isLoading ? <Skeleton className="h-40" /> : null}
      {meta.data ? (
        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardContent>
              <h2 className="text-[15px] font-semibold">Aplikasi</h2>
              <div className="mt-2">
                <KeyValue label="Nama" value={meta.data.app} />
                <KeyValue label="Versi" value={meta.data.version} />
                <KeyValue label="Environment" value={meta.data.environment} />
                <KeyValue label="Mode" value={<Badge variant={mode === "pilot" ? "info" : "warning"}>{mode.toUpperCase()}</Badge>} />
                <KeyValue label="LLM provider (konfigurasi)" value={meta.data.llm_provider} />
                <KeyValue label="LLM model (konfigurasi)" value={meta.data.llm_model} />
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent>
              <h2 className="text-[15px] font-semibold">Database</h2>
              <div className="mt-2">
                <KeyValue label="Path" value={<span className="font-mono text-[11px]">{dataDir || "tidak diketahui"}</span>} />
                <KeyValue label="Koneksi production" value={production ? "YA" : "TIDAK"} />
                <KeyValue label="Klasifikasi data" value={production ? "PRODUCTION" : mode === "pilot" ? "sesuai kebijakan pilot" : "SYNTHETIC / FICTIONAL"} />
              </div>
              {production ? (
                <p className="mt-2 text-[12px] font-medium text-danger">Production database terdeteksi - operasi tulis diblokir pada mode demo.</p>
              ) : (
                <p className="mt-2 text-[12px] text-success">Database demo/pilot terisolasi - production tidak tersentuh.</p>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardContent>
              <h2 className="text-[15px] font-semibold">Identitas saat ini</h2>
              <div className="mt-2">
                <KeyValue label="Actor ID" value={actorId} />
                <KeyValue label="Role" value={role} />
                <KeyValue label="Token mode" value={token ? "aktif (token di sesi ini)" : "tidak aktif"} />
              </div>
              <p className="mt-2 text-[12px] text-ink-2">
                {mode === "demo"
                  ? "Mode demo: identitas simulasi dipilih di sidebar. Backend tetap otoritas."
                  : "Mode pilot: identitas harus berasal dari autentikasi backend, bukan pilihan demo."}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardContent>
              <h2 className="text-[15px] font-semibold">Bantuan & dokumentasi</h2>
              <ul className="mt-2 space-y-1 text-[13px] text-ink-2">
                <li>Help Center (menu Pembelajaran)</li>
                <li>docs/USER_GUIDE.md</li>
                <li>docs/PRODUCT_MANUAL.md</li>
                <li>docs/TROUBLESHOOTING.md</li>
                <li>docs/RELEASE_CHECKLIST.md</li>
                <li>API docs: /docs (administrator teknis)</li>
              </ul>
            </CardContent>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
