import * as React from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  ChevronRight,
  ClipboardCheck,
  FileText,
  FolderSearch,
  GraduationCap,
  HelpCircle,
  LayoutDashboard,
  Menu,
  Moon,
  Settings,
  ShieldCheck,
  Sun,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/primitives";
import { useAuth, DEMO_ROLES } from "@/lib/auth/AuthProvider";
import { ApiError, request } from "@/lib/api/client";
import { useMeta } from "@/hooks/queries";
import { cn } from "@/lib/utils";

const NAV = [
  {
    group: "Workspace",
    items: [
      { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
      { to: "/investigations", label: "Investigations", icon: FolderSearch },
      { to: "/documents", label: "Documents", icon: FileText },
    ],
  },
  {
    group: "Quality",
    items: [
      { to: "/review", label: "Quality Review", icon: ClipboardCheck },
      { to: "/audit", label: "Audit", icon: ShieldCheck },
    ],
  },
  {
    group: "Learning",
    items: [
      { to: "/demo", label: "Demo Center", icon: GraduationCap },
      { to: "/help", label: "Help Center", icon: HelpCircle },
    ],
  },
  {
    group: "System",
    items: [{ to: "/settings", label: "Settings", icon: Settings }],
  },
];

function pageLabel(pathname: string): string {
  if (pathname.startsWith("/investigations/new")) return "Investigations baru";
  if (pathname.startsWith("/investigations/")) return "Workspace investigasi";
  if (pathname.startsWith("/investigations")) return "Investigations";
  if (pathname.startsWith("/documents")) return "Documents";
  if (pathname.startsWith("/review")) return "Quality Review";
  if (pathname.startsWith("/audit")) return "Audit";
  if (pathname.startsWith("/demo")) return "Demo Center";
  if (pathname.startsWith("/help")) return "Help Center";
  if (pathname.startsWith("/settings")) return "Settings";
  return "Overview";
}


function ThemeToggle() {
  const [dark, setDark] = React.useState(
    () => typeof document !== "undefined" && document.documentElement.classList.contains("dark"),
  );
  React.useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    try {
      localStorage.setItem("pg_theme", dark ? "dark" : "light");
    } catch {
      /* storage unavailable - theme stays for this session */
    }
  }, [dark]);
  return (
    <button
      type="button"
      aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
      title={dark ? "Light theme" : "Dark theme"}
      className="rounded-md border border-line p-1.5 text-ink-2 hover:bg-canvas hover:text-ink"
      onClick={() => setDark((value) => !value)}
    >
      {dark ? <Sun size={15} /> : <Moon size={15} />}
    </button>
  );
}

function EnvironmentBanner({ mode, dataDir }: { mode: string; dataDir: string }) {
  const production = dataDir.replace(/\\/g, "/").toLowerCase().includes("pharmaguard-ai/data");
  if (production) {
    return (
      <div role="alert" className="border-b border-danger/30 bg-danger-soft px-4 py-2 text-[12px] font-medium text-danger">
        PRODUCTION DATABASE DETECTED - write operations are blocked in demo mode. There is no automatic switch to production.
      </div>
    );
  }
  const pilot = mode === "pilot";
  return (
    <div className="border-b border-warning/30 bg-warning-soft px-4 py-2 text-[12px] text-warning">
      <span className="font-semibold">
        {pilot
          ? "PILOT ENVIRONMENT - PERSISTENT DATABASE - NOT GMP PRODUCTION"
          : "SYNTHETIC DEMO ENVIRONMENT - TEMPORARY DATABASE - NOT PRODUCTION"}
      </span>
      <span className="ml-2">
        Database: {dataDir || "unknown"} · Production connection: NO · Data: {pilot ? "per pilot policy" : "SYNTHETIC / FICTIONAL"}
      </span>
    </div>
  );
}

function DemoIdentityPanel() {
  const { actorId, role, setActor } = useAuth();
  return (
    <div className="rounded-md border border-white/15 bg-surface/5 p-3">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-white/70">
        Simulated demo identity
      </p>
      <p className="mt-1 text-[11px] leading-relaxed text-white/70">
        Synthetic data only. The backend remains the authority.
      </p>
      <Select
        aria-label="Demo role"
        className="mt-2 h-8 border-white/20 bg-navy-2 text-[12px] text-white"
        value={role}
        onChange={(e) => setActor(actorId, e.target.value)}
      >
        {DEMO_ROLES.map((r) => (
          <option key={r.value} value={r.value}>
            {r.label}
          </option>
        ))}
      </Select>
      <Input
        aria-label="Demo actor ID"
        className="mt-2 h-8 border-white/20 bg-navy-2 text-[12px] text-white"
        value={actorId}
        onChange={(e) => setActor(e.target.value, role)}
      />
    </div>
  );
}

export function AppShell() {
  const { pathname } = useLocation();
  const meta = useMeta();
  const { token, setToken, actorId, role } = useAuth();
  const [mobileOpen, setMobileOpen] = React.useState(false);
  const mode = (meta.data?.mode ?? "demo").toLowerCase();
  const pilotBlocked = mode === "pilot" && !token;

  const sidebar = (
    <div className="flex h-full flex-col bg-navy text-white">
      <div className="flex items-center justify-between px-4 py-4">
        <div>
          <p className="text-[15px] font-bold tracking-wide">PHARMAGUARD AI</p>
          <p className="text-[11px] text-white/70">Quality Investigation</p>
        </div>
        <button className="md:hidden" aria-label="Close navigation" onClick={() => setMobileOpen(false)}>
          <X size={18} />
        </button>
      </div>
      <nav className="pg-scroll flex-1 overflow-y-auto px-2 pb-3" aria-label="Navigation utama">
        {NAV.map((group) => (
          <div key={group.group} className="mt-3">
            <p className="px-3 text-[10px] font-semibold uppercase tracking-widest text-white/60">
              {group.group}
            </p>
            <div className="mt-1 space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      cn(
                        "flex items-center gap-2.5 rounded-md px-3 py-2 text-[13px] transition-colors",
                        isActive
                          ? "bg-surface/12 font-semibold text-white"
                          : "text-white/70 hover:bg-surface/8 hover:text-white",
                      )
                    }
                  >
                    <Icon size={15} />
                    {item.label}
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>
      <div className="px-3 pb-4">
        {mode === "demo" ? (
          <DemoIdentityPanel />
        ) : token ? (
          <div className="rounded-md border border-white/15 bg-surface/5 p-3 text-[11px] text-white/70">
            <p className="font-semibold text-white">Pilot session</p>
            <p className="mt-1 break-all">{actorId}</p>
            <p>Role: {role}</p>
            <Button
              className="mt-2 h-7 w-full border-white/25 bg-transparent text-white hover:bg-surface/10"
              size="sm"
              variant="secondary"
              onClick={() => setToken(undefined)}
            >
              Keluar
            </Button>
          </div>
        ) : (
          <div className="rounded-md border border-white/15 bg-surface/5 p-3 text-[11px] text-white/60">
            Pilot mode: sign in with a local account on the main page.
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-60 shrink-0 md:block">{sidebar}</aside>
      {mobileOpen ? (
        <div className="fixed inset-0 z-40 flex md:hidden">
          <div className="w-64">{sidebar}</div>
          <button className="flex-1 bg-black/40" aria-label="Close" onClick={() => setMobileOpen(false)} />
        </div>
      ) : null}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-line bg-surface/95 backdrop-blur">
          <div className="flex items-center justify-between gap-3 px-4 py-3 md:px-6">
            <div className="flex items-center gap-2 text-[13px] text-ink-2">
              <button className="md:hidden" aria-label="Open navigation" onClick={() => setMobileOpen(true)}>
                <Menu size={18} />
              </button>
              <span>PharmaGuard</span>
              <ChevronRight size={13} />
              <span className="font-medium text-ink">{pageLabel(pathname)}</span>
            </div>
            <div className="flex items-center gap-2">
              <ThemeToggle />
              <Badge variant={meta.isError ? "danger" : "teal"}>
                {meta.isError ? "API DISCONNECTED" : "API READY"}
              </Badge>
              <Badge variant={mode === "pilot" ? "info" : "warning"}>
                {mode.toUpperCase()} MODE
              </Badge>
              <Badge variant="neutral">v{meta.data?.version ?? "?"}</Badge>
            </div>
          </div>
          {meta.data ? <EnvironmentBanner mode={mode} dataDir={meta.data.data_dir} /> : null}
        </header>
        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 md:px-8">
          {pilotBlocked ? (
            <PilotTokenGate />
          ) : (
            <React.Suspense
              fallback={<p className="py-6 text-[13px] text-ink-2">Loading page...</p>}
            >
              <Outlet />
            </React.Suspense>
          )}
        </main>
        <footer className="border-t border-line px-4 py-3 text-[11px] text-ink-2 md:px-8">
          Synthetic prototype - not production-ready, not GMP-compliant. Decisions remain human.
        </footer>
      </div>
    </div>
  );
}

function PilotTokenGate() {
  const { setToken, setActor } = useAuth();
  const meta = useMeta();
  const oidc = (meta.data?.auth_mode ?? "").toLowerCase() === "oidc";
  const [username, setUsername] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [tokenValue, setTokenValue] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  async function login() {
    setBusy(true);
    setError(null);
    try {
      const res = await request<{ access_token: string; role: string }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      setActor(username, res.role);
      setToken(res.access_token);
    } catch (err) {
      // Same generic message for unknown user, disabled user and wrong password.
      setError(
        err instanceof ApiError && err.status === 401
          ? "Username atau password salah"
          : err instanceof Error
            ? err.message
            : String(err),
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto mt-10 max-w-lg rounded-lg border border-line bg-surface p-6">
      <h1 className="text-lg font-semibold">Masuk ke mode pilot</h1>
      <p className="mt-2 text-[13px] text-ink-2">
        Mode pilot memerlukan identitas terautentikasi dari backend. Identitas demo tidak
        digunakan pada mode pilot.
      </p>
      {oidc ? (
        <div className="mt-4">
          <Button className="w-full" onClick={() => (window.location.href = "/auth/oidc/login")}>
            Sign in with identity provider (SSO)
          </Button>
          <p className="mt-2 text-[12px] text-ink-2">
            You will be redirected to the official identity provider and then back to the application.
          </p>
        </div>
      ) : null}
      {error ? (
        <p className="mt-3 rounded-md border border-danger/30 bg-danger-soft px-3 py-2 text-[12px] text-danger">
          {error}
        </p>
      ) : null}
      <form
        hidden={oidc}
        className="mt-4 space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          void login();
        }}
      >
        <div>
          <label className="mb-1 block text-[12px] font-medium" htmlFor="pilot-user">Username</label>
          <Input id="pilot-user" value={username} autoComplete="username"
                 onChange={(e) => setUsername(e.target.value)} />
        </div>
        <div>
          <label className="mb-1 block text-[12px] font-medium" htmlFor="pilot-pass">Password</label>
          <Input id="pilot-pass" type="password" value={password} autoComplete="current-password"
                 onChange={(e) => setPassword(e.target.value)} />
        </div>
        <Button type="submit" disabled={busy || !username || !password}>
          {busy ? "Checking..." : "Masuk"}
        </Button>
      </form>
      <details className="mt-5 rounded-md border border-line p-3">
        <summary className="cursor-pointer text-[12px] font-medium text-ink-2">
          Technical access with a Bearer token
        </summary>
        <div className="mt-2 flex gap-2">
          <Input type="password" placeholder="Bearer token" value={tokenValue}
                 onChange={(e) => setTokenValue(e.target.value)} aria-label="Bearer token" />
          <Button variant="secondary" onClick={() => setToken(tokenValue.trim() || undefined)}
                  disabled={!tokenValue.trim()}>
            Gunakan token
          </Button>
        </div>
        <p className="mt-2 text-[11px] text-ink-2">The token is stored only in this session.</p>
      </details>
    </div>
  );
}
