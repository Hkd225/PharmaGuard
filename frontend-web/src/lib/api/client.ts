export interface Identity {
  actorId: string;
  role: string;
  token?: string;
}

// Demo identity is a prototype label; the backend remains the authority.
// Tokens are kept in memory/sessionStorage only, never localStorage.
let identity: Identity = {
  actorId: "qa-investigator@company.local",
  role: "qa_investigator",
};

export function setIdentity(next: Identity) {
  identity = next;
}

export function getIdentity(): Identity {
  return identity;
}

export class ApiError extends Error {
  status: number;
  detail: string;
  constructor(status: number, detail: string) {
    super(`${status} - ${detail}`);
    this.status = status;
    this.detail = detail;
  }
}

function userMessage(status: number, detail: string): string {
  switch (status) {
    case 401:
      return "Anda belum terautentikasi. Silakan masuk kembali.";
    case 403:
      return `Anda tidak memiliki izin untuk tindakan ini. ${detail}`;
    case 404:
      return "Data yang dicari tidak ditemukan.";
    case 409:
      return `Kondisi investigasi sudah berubah. Muat ulang data sebelum melanjutkan. ${detail}`;
    case 422:
      return `Beberapa informasi belum sesuai. ${detail}`;
    case 429:
      return "Terlalu banyak permintaan. Tunggu sebentar lalu coba lagi.";
    case 500:
      return "Terjadi kesalahan pada server. Operasi tidak dinyatakan berhasil.";
    default:
      return detail || `Permintaan gagal (HTTP ${status}).`;
  }
}

async function parseError(res: Response): Promise<ApiError> {
  let detail: string;
  try {
    const body = await res.json();
    detail = typeof body?.detail === "string" ? body.detail : JSON.stringify(body?.detail ?? body);
  } catch {
    detail = res.statusText;
  }
  return new ApiError(res.status, userMessage(res.status, detail));
}

export async function request<T>(
  path: string,
  options: RequestInit & { rawBody?: boolean } = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  if (identity.token) {
    headers.set("Authorization", `Bearer ${identity.token}`);
  } else {
    headers.set("X-Actor-Id", identity.actorId);
    headers.set("X-Actor-Role", identity.role);
  }
  if (!options.rawBody && options.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }
  // Double-submit CSRF token for cookie-authenticated mutations.
  const method = (options.method ?? "GET").toUpperCase();
  if (!identity.token && !["GET", "HEAD", "OPTIONS"].includes(method)) {
    const match = document.cookie.match(/(?:^|; )pg_csrf=([^;]+)/);
    if (match) headers.set("X-CSRF-Token", decodeURIComponent(match[1]));
  }
  let res: Response;
  try {
    res = await fetch(path, { ...options, headers });
  } catch {
    throw new ApiError(0, "API tidak terhubung. Pastikan server PharmaGuard berjalan.");
  }
  if (!res.ok) throw await parseError(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export function jsonBody(value: unknown): RequestInit {
  return { method: "POST", body: JSON.stringify(value) };
}

export function multipartBody(file: File): RequestInit & { rawBody?: boolean } {
  const form = new FormData();
  form.append("file", file, file.name);
  return { method: "POST", body: form, rawBody: true };
}

export async function downloadFile(path: string, filename: string): Promise<void> {
  const headers = new Headers();
  if (identity.token) {
    headers.set("Authorization", `Bearer ${identity.token}`);
  } else {
    headers.set("X-Actor-Id", identity.actorId);
    headers.set("X-Actor-Role", identity.role);
    const match = document.cookie.match(/(?:^|; )pg_csrf=([^;]+)/);
    if (match) headers.set("X-CSRF-Token", decodeURIComponent(match[1]));
  }
  const res = await fetch(path, { headers });
  if (!res.ok) throw await parseError(res);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
