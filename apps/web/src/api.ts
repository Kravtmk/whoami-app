// Клиент API. В проде nginx проксирует /api на сервис api, в dev это делает vite.

import { savedLang, type Lang } from "./i18n";
import type { Day, Figure, Highlight, Household, LinkCode, Period, Profile, Role, SkillStatus, SkillTest, User, Wheel } from "./types";

const BASE = "/api";
const TOKEN_KEY = "whoami.token";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public field?: string,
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

/** Текст ошибки сервера уже на языке человека. Пусто — покажем только номер (errorText). */
function apiError(body: unknown, status: number): ApiError {
  const d = (body as { detail?: unknown } | null)?.detail;
  if (typeof d === "string") return new ApiError(status, d);
  if (Array.isArray(d) && d.length) {
    // ошибки проверки полей: берём первую
    const first = d[0] as { msg?: string; loc?: unknown[] };
    const field = first.loc?.[first.loc.length - 1];
    return new ApiError(status, first.msg ?? "", field === undefined ? undefined : String(field));
  }
  return new ApiError(status, "");
}

async function request<T>(method: string, path: string, body?: unknown, form = false): Promise<T> {
  const headers: Record<string, string> = { "Accept-Language": savedLang() };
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
    throw apiError(data, res.status);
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
    language: Lang;
  }) => request<{ access_token: string }>("POST", "/auth/register", body),
  me: () => request<User>("GET", "/me"),
  setLanguage: (language: Lang) => request<User>("PATCH", "/me", { language }),
  household: () => request<Household>("GET", "/household"),
  addMember: (body: { name: string; login: string; password: string; timezone: string; language: Lang; is_admin: boolean }) =>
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

  profile: (userId?: number) => request<Profile>("GET", `/profile${q({ user_id: userId })}`),
  patchProfile: (body: { figure?: Figure; skills_shared?: boolean }) => request<Profile>("PATCH", "/profile", body),

  tests: () => request<SkillTest[]>("GET", "/tests"),
  answerTest: (testId: string, itemId: string, status: SkillStatus | null) =>
    request<SkillTest>("PUT", `/tests/${testId}/items/${itemId}`, { status }),

  linkCode: () => request<LinkCode>("POST", "/telegram/link-code"),
  unlinkTelegram: () => request<void>("DELETE", "/telegram/link"),
};
