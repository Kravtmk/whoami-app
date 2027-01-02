// Клиент API. В проде nginx проксирует /api на сервис api, в dev это делает vite.

import { savedLang, type Lang } from "./i18n";
import { inTelegram } from "./telegram";
import type { Achievement, AchievementFields, Calendar, Cleared, Day, Done, Figure, Highlight, Household, LinkCode, Period, PlanEvent, Profile, Role, RoleCategory, Sheet, SheetPeriod, SkillStatus, SkillTest, Target, User, Wheel } from "./types";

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

/** Ответ, за которым нет нашего сервера: он выключен, а отвечают nginx или Cloudflare (520–530). */
const GATEWAY = (status: number) => [502, 503, 504].includes(status) || (status >= 520 && status <= 530);

/** До сервера не достучались: то же самое потом может получиться. */
export function isOffline(e: unknown): boolean {
  return !(e instanceof ApiError) || GATEWAY(e.status);
}

/** Выключенный ноутбук может не ответить вовсе; дольше ждать нет смысла. */
const TIMEOUT_MS = 20_000;

let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(fn: () => void) {
  onUnauthorized = fn;
}

// В Telegram токен живёт только в памяти: на одном телефоне бывает несколько аккаунтов Telegram,
// а хранилище у них общее. Вход всё равно происходит заново при каждом открытии.
let memoryToken: string | null = null;

export const token = {
  get: () => (inTelegram ? memoryToken : localStorage.getItem(TOKEN_KEY)),
  set: (t: string) => {
    if (inTelegram) memoryToken = t;
    else localStorage.setItem(TOKEN_KEY, t);
  },
  clear: () => {
    if (inTelegram) memoryToken = null;
    else localStorage.removeItem(TOKEN_KEY);
  },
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
  } else if (body instanceof Blob) {
    headers["Content-Type"] = body.type;
    payload = body;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  // фото по слабой сети уходит долго, его не торопим
  const signal = body instanceof Blob ? undefined : AbortSignal.timeout?.(TIMEOUT_MS);
  const res = await fetch(BASE + path, { method, headers, body: payload, signal });
  if (res.status === 204) return undefined as T;
  // картинку нельзя просто указать в <img src>: запросу нужен токен
  if (res.ok && res.headers.get("Content-Type")?.startsWith("image/")) return (await res.blob()) as T;
  // «успех» не от нас: например, страница входа в чужой Wi-Fi
  if (res.ok && !res.headers.get("Content-Type")?.includes("json")) throw new TypeError("not our server");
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

interface Answered {
  event: PlanEvent;
  day: Day;
}

export const api = {
  login: (login: string, password: string) =>
    request<{ access_token: string }>("POST", "/auth/login", { username: login, password }, true),
  telegramLogin: (initData: string) =>
    request<{ access_token: string }>("POST", "/auth/telegram", { init_data: initData }),
  registration: () => request<{ open: boolean }>("GET", "/auth/registration"),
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
  setKidsView: (id: number, kids_view: boolean) => request<User>("PATCH", `/household/members/${id}`, { kids_view }),

  avatar: (id: number) => request<Blob>("GET", `/household/members/${id}/avatar`),
  putAvatar: (jpeg: Blob) => request<User>("PUT", "/me/avatar", jpeg),
  deleteAvatar: () => request<void>("DELETE", "/me/avatar"),

  roles: () => request<Role[]>("GET", "/roles"),
  addRole: (body: Partial<Role> & { name: string; client_id?: string }) => request<Role>("POST", "/roles", body),
  patchRole: (id: number, body: Partial<Role>) => request<Role>("PATCH", `/roles/${id}`, body),
  deleteRole: (id: number) => request<void>("DELETE", `/roles/${id}`),

  day: (day: string, userId?: number) => request<Day>("GET", `/days/${day}${q({ user_id: userId })}`),
  days: (since: string) => request<Day[]>("GET", `/days${q({ since })}`),
  addSegment: (day: string, target: Target, minutes: number, client_id?: string) => {
    const what = "roleId" in target ? { role_id: target.roleId } : { category: target.category };
    return request<Day>("POST", `/days/${day}/segments`, { ...what, note: target.note, minutes, source: "web", client_id });
  },
  setNote: (day: string, id: number, note: string) => request<Day>("PATCH", `/days/${day}/segments/${id}`, { note }),
  deleteSegment: (day: string, id: number) => request<void>("DELETE", `/days/${day}/segments/${id}`),
  addHighlight: (day: string, text: string, client_id?: string) =>
    request<Highlight>("POST", `/days/${day}/highlights`, { text, client_id }),
  deleteHighlight: (day: string, id: number) => request<void>("DELETE", `/days/${day}/highlights/${id}`),

  calendar: () => request<Calendar>("GET", "/calendar"),
  connectCalendar: (url: string) => request<Calendar>("PUT", "/calendar", { url }),
  disconnectCalendar: (id: number) => request<void>("DELETE", `/calendar/${id}`),
  hintCalendar: (id: number, hint: { role_id?: number; category?: RoleCategory }) =>
    request<Calendar>("PATCH", `/calendar/${id}`, hint),
  refreshCalendar: (force = false) => request<Calendar>("POST", `/calendar/refresh${q({ force: String(force) })}`),
  eventDone: (id: number, done: Done, client_id?: string) =>
    request<Answered>("PUT", `/calendar/events/${id}/answer`, {
      start_min: done.start, minutes: done.minutes, client_id,
      ...("roleId" in done ? { role_id: done.roleId } : { category: done.category }),
    }),
  eventSkip: (id: number) => request<Answered>("PUT", `/calendar/events/${id}/answer`, { skipped: true }),
  eventReset: (id: number) => request<Answered>("DELETE", `/calendar/events/${id}/answer`),

  wheel: (period: Period, date?: string, userId?: number) =>
    request<Wheel>("GET", `/wheel${q({ period, date, user_id: userId })}`),

  profile: (userId?: number) => request<Profile>("GET", `/profile${q({ user_id: userId })}`),
  patchProfile: (body: { figure?: Figure; skills_shared?: boolean }) => request<Profile>("PATCH", "/profile", body),

  sheet: (period: SheetPeriod, date: string) => request<Sheet>("GET", `/sheet${q({ period, date })}`),

  achievements: () => request<Achievement[]>("GET", "/achievements"),
  addAchievement: (body: AchievementFields) => request<Achievement>("POST", "/achievements", body),
  changeAchievement: (id: number, body: AchievementFields) => request<Achievement>("PUT", `/achievements/${id}`, body),
  deleteAchievement: (id: number) => request<void>("DELETE", `/achievements/${id}`),
  photo: (id: number) => request<Blob>("GET", `/achievements/${id}/photo`),
  putPhoto: (id: number, jpeg: Blob) => request<Achievement>("PUT", `/achievements/${id}/photo`, jpeg),
  deletePhoto: (id: number) => request<void>("DELETE", `/achievements/${id}/photo`),

  clearStatistics: (achievements: boolean) =>
    request<Cleared>("DELETE", `/me/statistics${q({ achievements: String(achievements) })}`),

  tests: () => request<SkillTest[]>("GET", "/tests"),
  answerTest: (testId: string, itemId: string, status: SkillStatus | null) =>
    request<SkillTest>("PUT", `/tests/${testId}/items/${itemId}`, { status }),

  changePassword: (old_password: string, new_password: string) =>
    request<{ access_token: string }>("POST", "/me/password", { old_password, new_password }),
  setMemberPassword: (id: number, admin_password: string, new_password: string) =>
    request<void>("POST", `/household/members/${id}/password`, { admin_password, new_password }),
  passwordCode: (login: string) => request<unknown>("POST", "/auth/password/code", { login }),
  resetPassword: (login: string, code: string, new_password: string) =>
    request<{ access_token: string }>("POST", "/auth/password/reset", { login, code, new_password }),

  linkCode: (password: string) => request<LinkCode>("POST", "/telegram/link-code", { password }),
  unlinkTelegram: () => request<void>("DELETE", "/telegram/link"),
};
