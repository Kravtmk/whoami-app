// Клиент API. В проде nginx проксирует /api на сервис api, в dev это делает vite.

import type { Day, Highlight, Household, LinkCode, Period, Role, User, Wheel } from "./types";

const BASE = "/api";
const TOKEN_KEY = "whoami.token";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(fn: () => void) {
  onUnauthorized = fn;
}

export const token = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

function detail(body: unknown, status: number): string {
  const d = (body as { detail?: unknown } | null)?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d) && d.length) {
    // ошибки валидации pydantic: берём первое сообщение
    const first = d[0] as { msg?: string; loc?: unknown[] };
    const field = first.loc?.[first.loc.length - 1];
    return field ? `${field}: ${first.msg}` : (first.msg ?? `Ошибка ${status}`);
  }
  return `Ошибка ${status}`;
}

async function request<T>(method: string, path: string, body?: unknown, form = false): Promise<T> {
  const headers: Record<string, string> = {};
  const t = token.get();
  if (t) headers.Authorization = `Bearer ${t}`;
  let payload: BodyInit | undefined;
  if (form) {
    payload = new URLSearchParams(body as Record<string, string>);
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const res = await fetch(BASE + path, { method, headers, body: payload });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && t) onUnauthorized();
    throw new ApiError(res.status, detail(data, res.status));
  }
  return data as T;
}

const q = (params: Record<string, string | number | undefined>) => {
  const s = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined) s.set(k, String(v));
  const str = s.toString();
  return str ? `?${str}` : "";
};

export const api = {
  login: (login: string, password: string) =>
    request<{ access_token: string }>("POST", "/auth/login", { username: login, password }, true),
  register: (body: {
    household_name: string;
    name: string;
    login: string;
    password: string;
    timezone: string;
  }) => request<{ access_token: string }>("POST", "/auth/register", body),
  me: () => request<User>("GET", "/me"),
  household: () => request<Household>("GET", "/household"),
  addMember: (body: { name: string; login: string; password: string; timezone: string; is_admin: boolean }) =>
    request<User>("POST", "/household/members", body),

  roles: () => request<Role[]>("GET", "/roles"),
  addRole: (body: Partial<Role> & { name: string }) => request<Role>("POST", "/roles", body),
  patchRole: (id: number, body: Partial<Role>) => request<Role>("PATCH", `/roles/${id}`, body),
  deleteRole: (id: number) => request<void>("DELETE", `/roles/${id}`),

  day: (day: string, userId?: number) => request<Day>("GET", `/days/${day}${q({ user_id: userId })}`),
  addSegment: (day: string, role_id: number, minutes: number, note?: string) =>
    request<Day>("POST", `/days/${day}/segments`, { role_id, minutes, note: note || null, source: "web" }),
  deleteSegment: (day: string, id: number) => request<void>("DELETE", `/days/${day}/segments/${id}`),
  addHighlight: (day: string, text: string) => request<Highlight>("POST", `/days/${day}/highlights`, { text }),
  deleteHighlight: (day: string, id: number) => request<void>("DELETE", `/days/${day}/highlights/${id}`),

  wheel: (period: Period, date?: string, userId?: number) =>
    request<Wheel>("GET", `/wheel${q({ period, date, user_id: userId })}`),

  linkCode: () => request<LinkCode>("POST", "/telegram/link-code"),
  unlinkTelegram: () => request<void>("DELETE", "/telegram/link"),
};
