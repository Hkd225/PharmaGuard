import * as React from "react";
import { getIdentity, request, setIdentity } from "@/lib/api/client";

export const DEMO_ROLES = [
  { value: "qa_investigator", label: "QA Investigator" },
  { value: "qa_reviewer", label: "QA Reviewer" },
  { value: "qa_approver", label: "QA Approver" },
  { value: "qa_auditor", label: "QA Auditor" },
  { value: "it_admin", label: "IT Admin" },
] as const;

interface AuthContextValue {
  actorId: string;
  role: string;
  token?: string;
  setActor: (actorId: string, role: string) => void;
  setToken: (token?: string) => void;
}

const AuthContext = React.createContext<AuthContextValue | null>(null);

const DEFAULT_ACTOR = "qa-investigator@company.local";
// Per-tab session only: cleared when the tab closes; never localStorage.
const TOKEN_KEY = "pharmaguard_session_token";

function readStoredToken(): string | undefined {
  try {
    return sessionStorage.getItem(TOKEN_KEY) ?? undefined;
  } catch {
    return undefined;
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const initial = getIdentity();
  const [actorId, setActorId] = React.useState(initial.actorId || DEFAULT_ACTOR);
  const [role, setRole] = React.useState(initial.role || "qa_investigator");
  const [token, setTokenState] = React.useState<string | undefined>(initial.token ?? readStoredToken());

  React.useEffect(() => {
    setIdentity({ actorId, role, token });
  }, [actorId, role, token]);

  // Re-verify a restored token with the backend and restore the server role.
  React.useEffect(() => {
    if (!token) return;
    request<{ actor_id: string; role: string }>("/auth/me")
      .then((me) => {
        setActorId(me.actor_id);
        setRole(me.role);
      })
      .catch(() => {
        try {
          sessionStorage.removeItem(TOKEN_KEY);
        } catch {
          /* ignore */
        }
        setTokenState(undefined);
      });
  }, [token]);

  const value: AuthContextValue = {
    actorId,
    role,
    token,
    setActor: (nextId, nextRole) => {
      setActorId(nextId);
      setRole(nextRole);
    },
    setToken: (next) => {
      setTokenState(next);
      try {
        if (next) sessionStorage.setItem(TOKEN_KEY, next);
        else sessionStorage.removeItem(TOKEN_KEY);
      } catch {
        /* storage unavailable - keep in-memory only */
      }
    },
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = React.useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}
