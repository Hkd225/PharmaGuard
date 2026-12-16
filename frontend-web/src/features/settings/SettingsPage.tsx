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
      <PageHeader title="Settings & Status" description="Active configuration and connection status. No secrets are displayed." />
      {meta.isLoading ? <Skeleton className="h-40" /> : null}
      {meta.data ? (
        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardContent>
              <h2 className="text-[15px] font-semibold">Application</h2>
              <div className="mt-2">
                <KeyValue label="Name" value={meta.data.app} />
                <KeyValue label="Version" value={meta.data.version} />
                <KeyValue label="Environment" value={meta.data.environment} />
                <KeyValue label="Mode" value={<Badge variant={mode === "pilot" ? "info" : "warning"}>{mode.toUpperCase()}</Badge>} />
                <KeyValue label="LLM provider (configuration)" value={meta.data.llm_provider} />
                <KeyValue label="LLM model (configuration)" value={meta.data.llm_model} />
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent>
              <h2 className="text-[15px] font-semibold">Database</h2>
              <div className="mt-2">
                <KeyValue label="Path" value={<span className="font-mono text-[11px]">{dataDir || "unknown"}</span>} />
                <KeyValue label="Production connection" value={production ? "YES" : "NO"} />
                <KeyValue label="Data classification" value={production ? "PRODUCTION" : mode === "pilot" ? "per pilot policy" : "SYNTHETIC / FICTIONAL"} />
              </div>
              {production ? (
                <p className="mt-2 text-[12px] font-medium text-danger">Production database detected - write operations are blocked in demo mode.</p>
              ) : (
                <p className="mt-2 text-[12px] text-success">Demo/pilot database is isolated - production is untouched.</p>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardContent>
              <h2 className="text-[15px] font-semibold">Current identity</h2>
              <div className="mt-2">
                <KeyValue label="Actor ID" value={actorId} />
                <KeyValue label="Role" value={role} />
                <KeyValue label="Token mode" value={token ? "aktif (token di sesi ini)" : "inactive"} />
              </div>
              <p className="mt-2 text-[12px] text-ink-2">
                {mode === "demo"
                  ? "Demo mode: simulated identity selected in the sidebar. The backend remains authoritative."
                  : "Pilot mode: identity must come from backend authentication, not a demo selection."}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardContent>
              <h2 className="text-[15px] font-semibold">Help & documentation</h2>
              <ul className="mt-2 space-y-1 text-[13px] text-ink-2">
                <li>Help Center (Learning menu)</li>
                <li>docs/USER_GUIDE.md</li>
                <li>docs/PRODUCT_MANUAL.md</li>
                <li>docs/TROUBLESHOOTING.md</li>
                <li>docs/RELEASE_CHECKLIST.md</li>
                <li>API docs: /docs (technical administrator)</li>
              </ul>
            </CardContent>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
