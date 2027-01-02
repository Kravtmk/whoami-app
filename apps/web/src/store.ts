// Копия данных в этом браузере и очередь изменений. Экраны «День», «Роли» и «Колесо» работают
// только с ней: запись сразу видна, а на сервер уходит, когда он доступен. Как это устроено
// и что происходит с конфликтами — в README.md рядом.

import { useSyncExternalStore } from "react";
import { api, ApiError, isOffline, token } from "./api";
import { DAY_MINUTES } from "./format";
import { roleEntries, type Entry } from "./history";
import { DICTS, savedLang } from "./i18n";
import {
  applyOps, dayView, dropUnsent, noteUnsent, replaceId, roleHasTime, wheelView,
  type Change, type DayCopy, type Op, type RoleChange, type Snapshot,
} from "./offline";
import { inTelegram } from "./telegram";
import type { Achievement, Answer, Calendar, Day, Household, Period, PlanEvent, Profile, Role, RoleCategory, Target, User, Wheel } from "./types";

interface State {
  me: User | null;
  household: Household | null;
  /** null — сервер ещё ни разу не отдал данные */
  snapshot: Snapshot | null;
  /** ждут отправки, по порядку */
  ops: Op[];
  /** сервер не принял; решает человек */
  rejected: Op[];
  /** временный номер → настоящий: экран мог запомнить временный */
  ids: Record<string, number>;
  /** последние ответы про других членов семьи */
  family: Record<string, unknown>;
}

const KEY = "whoami.data.";
const EMPTY: State = { me: null, household: null, snapshot: null, ops: [], rejected: [], ids: {}, family: {} };
const FAMILY_MAX = 40;
const IDS_MAX = 500;
/** сколько раз повторять запись, на которой сервер падает, прежде чем показать её человеку */
const MAX_TRIES = 5;
const RETRY_MS = 30_000;
const FRESH_MS = 10_000;

const text = () => DICTS[savedLang()].sync;

/* ---------- хранилище ---------- */

/** Чей токен, того и данные: на одном устройстве могут входить разные люди. */
function currentUser(): number | null {
  try {
    const payload = token.get()!.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return Number((JSON.parse(atob(payload)) as { sub: string }).sub) || null;
  } catch {
    return null;
  }
}

// Каждый раз смотрим в localStorage: другая вкладка могла его поменять. Разбираем, только если поменяла.
let parsed: { key: string; raw: string | null; state: State } | null = null;

function read(user: number): State {
  const key = KEY + user;
  const raw = localStorage.getItem(key);
  if (parsed?.key !== key || parsed.raw !== raw)
    parsed = { key, raw, state: raw ? { ...EMPTY, ...(JSON.parse(raw) as State) } : EMPTY };
  return parsed.state;
}

/** Копия и очередь лежат одной строкой: запись либо сохранилась целиком, либо не сохранилась. */
function update(user: number, fn: (s: State) => Partial<State>, silent = false): void {
  const state = { ...read(user), ...fn(read(user)) };
  const raw = JSON.stringify(state);
  try {
    localStorage.setItem(KEY + user, raw);
  } catch {
    throw new ApiError(0, text().noSpace); // не делаем вид, что записали
  }
  parsed = { key: KEY + user, raw, state };
  if (!silent) changed();
}

/* ---------- что видят экраны ---------- */

export interface Status {
  /** растёт при каждом изменении данных */
  rev: number;
  /** последняя попытка связаться с сервером не удалась */
  offline: boolean;
  pending: number;
  rejected: Op[];
}

let status: Status = { rev: 0, offline: false, pending: 0, rejected: [] };
const listeners = new Set<() => void>();

function changed(offline = status.offline): void {
  const user = currentUser();
  const s = user === null ? EMPTY : read(user);
  status = { rev: status.rev + 1, offline, pending: s.ops.length, rejected: s.rejected };
  for (const fn of listeners) fn();
}

function setOffline(offline: boolean): void {
  if (offline !== status.offline) changed(offline);
}

export function useSync(): Status {
  return useSyncExternalStore(
    (fn) => {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
    () => status,
  );
}

/* ---------- вход и выход ---------- */

/** Кто вошёл в прошлый раз: с этим приложение открывается без сервера. */
export function savedSession(): { me: User; household: Household } | null {
  const user = inTelegram ? null : currentUser();
  if (user === null) return null;
  const { me, household } = read(user);
  return me && household && { me, household };
}

export function saveSession(me: User, household: Household): void {
  if (!inTelegram) update(me.id, () => ({ me, household }));
}

/**
 * Стереть копию с устройства; звать до token.clear(). keepQueue — вход истёк сам: неотправленное
 * остаётся и уйдёт, когда этот же человек войдёт снова.
 */
export function forget(keepQueue: boolean): void {
  const user = inTelegram ? null : currentUser();
  if (user === null) return;
  const { ops, rejected } = read(user);
  if (keepQueue && ops.length + rejected.length > 0) update(user, () => ({ ...EMPTY, ops, rejected }));
  else localStorage.removeItem(KEY + user);
  parsed = null;
}

/** Сколько записей пропадёт, если выйти сейчас. */
export function unsent(): number {
  const user = inTelegram ? null : currentUser();
  return user === null ? 0 : read(user).ops.length + read(user).rejected.length;
}

/* ---------- отправка ---------- */

const real = (s: State, id: number) => s.ids[id] ?? id;

/** Повтор любой операции безопасен: у новых записей есть client_id, остальное и так идемпотентно. */
async function send(user: number, op: Op): Promise<void> {
  // роль или запись, на которую ссылаются, сервер так и не принял
  const lost = ("roleId" in op && op.roleId < 0) || ("segmentId" in op && op.segmentId < 0) ||
    ("highlightId" in op && op.highlightId < 0);
  if (lost) {
    if (op.kind === "segment.add" || op.kind === "event.done") throw new ApiError(404, text().noRole);
    return done(user, op);
  }
  switch (op.kind) {
    case "role.add": {
      const role = await api
        .addRole({ name: op.name, category: op.category, client_id: op.id })
        .catch(async (e: unknown) => {
          // такую же роль уже завели на другом устройстве: пользуемся ею
          const same = e instanceof ApiError && e.status === 409 && (await api.roles()).find((r) => r.name === op.name);
          if (!same) throw e;
          return same;
        });
      return done(user, op, role.id, (b) => ({ ...b, roles: [...b.roles.filter((r) => r.id !== role.id), role] }));
    }
    case "role.patch": {
      const role = await api.patchRole(op.roleId, op.change);
      return done(user, op, undefined, (b) => ({ ...b, roles: b.roles.map((r) => (r.id === role.id ? role : r)) }));
    }
    case "role.delete":
      await gone(api.deleteRole(op.roleId));
      return done(user, op, undefined, (b) => applyOps(b, [op]));
    case "segment.add": {
      const day = await api.addSegment(op.day, op, op.minutes, op.id);
      const id = day.segments.find((s) => s.client_id === op.id)?.id;
      return done(user, op, id, (b) => ({
        ...b, days: { ...b.days, [op.day]: { segments: day.segments, highlights: day.highlights } },
      }));
    }
    case "segment.note":
      await gone(api.setNote(op.day, op.segmentId, op.note));
      return done(user, op, undefined, (b) => applyOps(b, [op]));
    case "segment.delete":
      await gone(api.deleteSegment(op.day, op.segmentId));
      return done(user, op, undefined, (b) => applyOps(b, [op]));
    case "event.done": {
      const r = await api.eventDone(op.eventId, op, op.id);
      return done(user, op, r.event.segment_id ?? undefined, (b) => answered(b, r));
    }
    case "event.skip":
    case "event.reset": {
      const ask = op.kind === "event.skip" ? api.eventSkip : api.eventReset;
      const r = await ask(op.eventId).catch((e: unknown) => {
        // событие тем временем исчезло из календаря: отвечать уже не на что
        if (e instanceof ApiError && e.status === 404) return null;
        throw e;
      });
      return done(user, op, undefined, (b) => (r ? answered(b, r) : b));
    }
    case "highlight.add": {
      const h = await api.addHighlight(op.day, op.text, op.id);
      return done(user, op, h.id, (b) => applyOps(b, [{ ...op, tempId: h.id }]));
    }
    case "highlight.delete":
      await gone(api.deleteHighlight(op.day, op.highlightId));
      return done(user, op, undefined, (b) => applyOps(b, [op]));
  }
}

/** Ответ сервера про событие: и само событие, и день, в который попало время. */
function answered(b: Snapshot, { event, day }: { event: PlanEvent; day: Day }): Snapshot {
  return {
    ...b,
    days: { ...b.days, [day.day]: { segments: day.segments, highlights: day.highlights } },
    calendar: b.calendar && {
      ...b.calendar, events: b.calendar.events.map((e) => (e.id === event.id ? event : e)),
    },
  };
}

/** Удаляем или подписываем то, чего уже нет, — значит, всё в порядке. */
async function gone(request: Promise<unknown>): Promise<void> {
  await request.catch((e: unknown) => {
    if (!(e instanceof ApiError && e.status === 404)) throw e;
  });
}

/** Одной записью: убрать из очереди, учесть в копии, подставить настоящий номер. */
function done(user: number, op: Op, id?: number, fold: (b: Snapshot) => Snapshot = (b) => b): void {
  update(user, (s) => {
    const next: Partial<State> = {
      ops: s.ops.filter((x) => x.id !== op.id),
      snapshot: s.snapshot && fold(s.snapshot),
    };
    if ("tempId" in op && id !== undefined) {
      next.ops = replaceId(next.ops!, op.tempId, id);
      next.rejected = replaceId(s.rejected, op.tempId, id);
      next.ids = Object.fromEntries([...Object.entries(s.ids), [String(op.tempId), id]].slice(-IDS_MAX));
    }
    return next;
  });
}

/** Вошёл другой человек или вышли: чужим токеном ничего не отправляем и не сохраняем. */
class UserChanged extends Error {}

function check(user: number): void {
  if (currentUser() !== user) throw new UserChanged();
}

async function flush(user: number): Promise<void> {
  for (;;) {
    check(user);
    const op = read(user).ops[0];
    if (!op) return;
    const mark = (change: Partial<Op>) =>
      update(user, (s) => ({ ops: s.ops.map((x) => (x.id === op.id ? ({ ...x, ...change } as Op) : x)) }));
    if (!op.sent) mark({ sent: true });
    try {
      await send(user, op);
    } catch (e) {
      check(user);
      if (!(e instanceof ApiError) || isOffline(e) || [0, 401, 408, 429].includes(e.status)) throw e;
      const tries = (op.tries ?? 0) + 1;
      if (e.status >= 500 && tries < MAX_TRIES) {
        mark({ tries });
        throw e;
      }
      const error = e.message || DICTS[savedLang()].errorStatus(e.status);
      update(user, (s) => ({
        ops: s.ops.filter((x) => x.id !== op.id),
        rejected: [...s.rejected, { ...op, error }],
      }));
    }
  }
}

async function pull(user: number): Promise<void> {
  // этот и прошлый год: хватает на любое колесо, а копия остаётся небольшой
  const since = `${new Date().getFullYear() - 1}-01-01`;
  const [roles, list, calendar] = await Promise.all([api.roles(), api.days(since), api.calendar()]);
  check(user);
  const days = Object.fromEntries(list.map((d) => [d.day, { segments: d.segments, highlights: d.highlights }]));
  update(user, () => ({ snapshot: { since, roles, days, calendar } }));
}

const keepCalendar = (calendar: Calendar) => (s: State): Partial<State> => ({
  snapshot: s.snapshot && { ...s.snapshot, calendar },
});

/** Google отвечает секунды, поэтому сначала показываем свой план, а потом перечитываем календарь. */
async function askGoogle(user: number): Promise<void> {
  const calendar = await api.refreshCalendar();
  check(user);
  update(user, keepCalendar(calendar));
}

let running: Promise<void> | null = null;
let syncedAt = 0;

/** Отправить очередь, потом забрать свежее. Ошибок не бросает: итог в Status. */
export function sync(): Promise<void> {
  if (inTelegram || currentUser() === null) return Promise.resolve();
  running ??= exclusive(async () => {
    const user = currentUser();
    if (user === null) return;
    try {
      do {
        await flush(user);
        await pull(user);
        setOffline(false);
        if (read(user).ops.length === 0 && read(user).snapshot?.calendar?.stale) await askGoogle(user);
      } while (read(user).ops.length > 0); // записали, пока ждали ответа
      syncedAt = Date.now();
      setOffline(false);
    } catch (e) {
      if (!(e instanceof UserChanged)) setOffline(true);
    }
  }).finally(() => {
    running = null;
  });
  return running;
}

/** Две вкладки не отправляют одну очередь одновременно. */
function exclusive(fn: () => Promise<void>): Promise<void> {
  return navigator.locks ? navigator.locks.request("whoami.sync", fn) : fn();
}

/** Свежие данные при переходе между экранами, но не чаще раза в 10 секунд. */
export function refresh(): void {
  if (Date.now() - syncedAt > FRESH_MS) void sync();
}

/** Когда пробовать снова. В фоне iPhone приложение не запускает, поэтому только пока оно открыто. */
export function startSync(): () => void {
  if (inTelegram) return () => {};
  const visible = () => document.visibilityState === "visible";
  const onVisible = () => visible() && void sync();
  const onStorage = (e: StorageEvent) => e.key?.startsWith(KEY) && changed();
  const timer = setInterval(() => {
    if (visible() && (status.offline || status.pending > 0)) void sync();
  }, RETRY_MS);
  window.addEventListener("online", onVisible);
  window.addEventListener("storage", onStorage);
  document.addEventListener("visibilitychange", onVisible);
  // просим браузер не чистить хранилище, когда на диске тесно
  void navigator.storage?.persist?.().catch(() => false);
  void sync();
  return () => {
    clearInterval(timer);
    window.removeEventListener("online", onVisible);
    window.removeEventListener("storage", onStorage);
    document.removeEventListener("visibilitychange", onVisible);
  };
}

/* ---------- отклонённое сервером ---------- */

export function retryRejected(): void {
  const user = currentUser();
  if (user === null) return;
  update(user, (s) => ({
    ops: [...s.rejected.map(({ error: _error, tries: _tries, ...op }) => op as Op), ...s.ops],
    rejected: [],
  }));
  void sync();
}

export function dropRejected(id: string): void {
  const user = currentUser();
  if (user !== null) update(user, (s) => ({ rejected: s.rejected.filter((x) => x.id !== id) }));
}

/* ---------- данные для экранов ---------- */

/** crypto.randomUUID есть только на https и localhost. */
function uuid(): string {
  if (crypto.randomUUID) return crypto.randomUUID();
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
  return [h.slice(0, 8), h.slice(8, 12), h.slice(12, 16), h.slice(16, 20), h.slice(20)].join("-");
}

let lastTemp = 0;
/** Отрицательный, чтобы не совпасть с номером сервера, и всегда меньше предыдущего. */
function tempId(): number {
  lastTemp = Math.min(lastTemp - 1, -Date.now() * 1000);
  return lastTemp;
}

function signedIn(): number {
  const user = currentUser();
  if (user === null) throw new ApiError(401, "");
  return user;
}

/** Копия вместе с очередью. Если копии ещё нет, ждём первую загрузку. */
async function view(): Promise<Snapshot> {
  const user = signedIn();
  if (!read(user).snapshot) await sync();
  const { snapshot, ops } = read(user);
  if (!snapshot) throw new TypeError("offline");
  return applyOps(snapshot, ops);
}

function push(change: Change): void {
  update(signedIn(), (s) => ({ ops: [...s.ops, { ...change, id: uuid() }] }));
  void sync();
}

/** Удалить: неотправленное просто исчезает из очереди, остальное удалит сервер. */
function remove(id: number, change: (id: number) => Change): void {
  const user = signedIn();
  const known = real(read(user), id);
  const ops = known < 0 ? dropUnsent(read(user).ops, known) : null;
  if (ops) update(user, () => ({ ops }));
  else push(change(known));
}

/** Чужие данные не меняем, поэтому очередь не нужна: нет связи — показываем прошлый ответ. */
async function remembered<T>(key: string, load: () => Promise<T>): Promise<T> {
  const user = signedIn();
  try {
    const value = await load();
    if (currentUser() === user) {
      const remember = ({ family: { [key]: _old, ...rest } }: State) => ({
        family: Object.fromEntries([...Object.entries(rest), [key, value]].slice(-FAMILY_MAX)),
      });
      // молча: своих данных это не меняет, а экран иначе запросил бы то же самое по кругу
      update(user, remember, true);
    }
    return value;
  } catch (e) {
    const old = currentUser() === user ? read(user).family[key] : undefined;
    if (isOffline(e) && old !== undefined) return old as T;
    throw e;
  }
}

const local = {
  async roles(): Promise<Role[]> {
    return (await view()).roles;
  },

  async addRole(name: string, category: RoleCategory): Promise<void> {
    if ((await view()).roles.some((r) => r.name === name)) throw new ApiError(409, text().roleExists);
    push({ kind: "role.add", tempId: tempId(), name, category });
  },

  async patchRole(id: number, change: RoleChange): Promise<Role> {
    push({ kind: "role.patch", roleId: real(read(signedIn()), id), change });
    const role = (await view()).roles.find((r) => r.id === real(read(signedIn()), id));
    if (!role) throw new ApiError(404, text().noRole);
    return role;
  },

  async deleteRole(id: number): Promise<void> {
    const known = real(read(signedIn()), id);
    // 409 — роль с временем не удаляется, только выключается; о более старых днях скажет сервер
    if (roleHasTime(await view(), known)) throw new ApiError(409, "");
    remove(known, (roleId) => ({ kind: "role.delete", roleId }));
  },

  async day(date: string, userId?: number): Promise<Day> {
    if (userId !== undefined) return remembered(`day ${userId} ${date}`, () => api.day(date, userId));
    const user = signedIn();
    const v = await view();
    if (date >= v.since) return dayView(user, date, v);
    // раньше копии: спрашиваем сервер и накладываем то, что ещё не отправлено
    const old = await api.day(date);
    return dayView(user, date, applyOps({ ...v, days: { [date]: old } }, read(user).ops.filter((op) => "day" in op)));
  },

  async addSegment(date: string, target: Target, minutes: number): Promise<Day> {
    const v = await view();
    let what: { roleId: number; roleName: string } | { category: RoleCategory };
    if ("roleId" in target) {
      const roleId = real(read(signedIn()), target.roleId);
      const role = v.roles.find((r) => r.id === roleId);
      if (!role) throw new ApiError(404, text().noRole);
      what = { roleId, roleName: role.name };
    } else what = { category: target.category };
    const { tracked_minutes } = await local.day(date);
    if (tracked_minutes + minutes > DAY_MINUTES) throw new ApiError(409, text().dayFull);
    push({ kind: "segment.add", tempId: tempId(), day: date, minutes, note: target.note, ...what });
    return local.day(date);
  },

  /** План из календаря; null — копия ещё старая, без него. */
  calendar: async (): Promise<Calendar | null> => (await view()).calendar ?? null,

  async answerEvent(event: PlanEvent, answer: Answer): Promise<void> {
    const v = await view();
    const { day, id: eventId, title } = event;
    if (answer === "skip" || answer === "reset") return push({ kind: `event.${answer}`, day, eventId });
    const { start, minutes } = answer;
    let what: { roleId: number; roleName: string } | { category: RoleCategory };
    if ("roleId" in answer) {
      const roleId = real(read(signedIn()), answer.roleId);
      const role = v.roles.find((r) => r.id === roleId);
      if (!role) throw new ApiError(404, text().noRole);
      what = { roleId, roleName: role.name };
    } else what = { category: answer.category };
    if ((await local.day(day)).tracked_minutes + minutes > DAY_MINUTES) throw new ApiError(409, text().dayFull);
    push({ kind: "event.done", tempId: tempId(), day, eventId, title, start, minutes, ...what });
  },

  /** Подключить, отключить и перечитать можно только со связью. */
  async connectCalendar(url: string): Promise<void> {
    const calendar = await api.connectCalendar(url);
    update(signedIn(), keepCalendar(calendar));
  },

  async disconnectCalendar(id: number): Promise<void> {
    await api.disconnectCalendar(id);
    await sync();
  },

  async hintCalendar(id: number, hint: { role_id?: number; category?: RoleCategory }): Promise<void> {
    const calendar = await api.hintCalendar(id, hint);
    update(signedIn(), keepCalendar(calendar));
  },

  async refreshCalendar(): Promise<void> {
    await sync(); // ответы в очереди не должны потеряться под свежим планом
    const calendar = await api.refreshCalendar(true);
    update(signedIn(), keepCalendar(calendar));
  },

  /** Свои записи по дням начиная с since. */
  async days(since: string): Promise<Record<string, DayCopy>> {
    const v = await view();
    if (since >= v.since) return v.days;
    const days = Object.fromEntries((await api.days(since)).map((d) => [d.day, d]));
    return applyOps({ ...v, days }, read(signedIn()).ops).days;
  },

  /** Подписать уже внесённую запись; пустая строка убирает подпись. */
  async setNote(day: string, id: number, note: string): Promise<void> {
    const user = signedIn();
    const known = real(read(user), id);
    const ops = known < 0 ? noteUnsent(read(user).ops, known, note) : null;
    if (ops) update(user, () => ({ ops }));
    else push({ kind: "segment.note", day, segmentId: known, note });
  },

  /** Своё время в роли начиная с дня since, новое сверху. */
  async roleEntries(roleId: number, since: string): Promise<Entry[]> {
    return roleEntries(await local.days(since), real(read(signedIn()), roleId), since);
  },

  async deleteSegment(day: string, id: number): Promise<void> {
    remove(id, (segmentId) => ({ kind: "segment.delete", day, segmentId }));
  },

  async addHighlight(day: string, value: string): Promise<void> {
    await local.day(day); // день раньше копии без сервера не показать, значит и писать в него нельзя
    push({ kind: "highlight.add", tempId: tempId(), day, text: value });
  },

  async deleteHighlight(day: string, id: number): Promise<void> {
    remove(id, (highlightId) => ({ kind: "highlight.delete", day, highlightId }));
  },

  async wheel(period: Period, date: string, userId?: number): Promise<Wheel> {
    const mine = userId === undefined && wheelView(signedIn(), period, date, await view());
    return mine || remembered(`wheel ${userId ?? "me"} ${period} ${date}`, () => api.wheel(period, date, userId));
  },

  // детская вкладка «Я»: без сервера показываем то, что видели в прошлый раз
  profile: (): Promise<Profile> => remembered("my profile", () => api.profile()),
  achievements: (): Promise<Achievement[]> => remembered("my achievements", api.achievements),

  /** Стереть всё. Сначала отправляем очередь, иначе она вернула бы стёртое. */
  async clearStatistics(achievements: boolean) {
    await sync();
    const user = signedIn();
    if (read(user).ops.length > 0) throw new TypeError("offline");
    const cleared = await api.clearStatistics(achievements);
    update(user, () => ({ rejected: [] }));
    await sync();
    return cleared;
  },

  /** Номер роли после отправки, если экран запомнил временный. */
  realId: (id: number): number => real(read(signedIn()), id),
};

export type Data = typeof local;

/**
 * Внутри Telegram всё сразу идёт на сервер: хранилище там общее для нескольких аккаунтов телефона,
 * а открыть приложение без сервера Telegram всё равно не даст.
 */
const direct: Data = {
  roles: api.roles,
  addRole: async (name, category) => void (await api.addRole({ name, category })),
  patchRole: api.patchRole,
  deleteRole: api.deleteRole,
  day: api.day,
  addSegment: (date, target, minutes) => api.addSegment(date, target, minutes),
  setNote: async (day, id, note) => void (await api.setNote(day, id, note)),
  roleEntries: async (roleId, since) =>
    roleEntries(Object.fromEntries((await api.days(since)).map((d) => [d.day, d])), roleId, since),
  calendar: async () => {
    const calendar = await api.calendar();
    return calendar.stale ? api.refreshCalendar() : calendar;
  },
  answerEvent: async (event, answer) => {
    if (answer === "skip") await api.eventSkip(event.id);
    else if (answer === "reset") await api.eventReset(event.id);
    else await api.eventDone(event.id, answer);
  },
  connectCalendar: async (url) => void (await api.connectCalendar(url)),
  disconnectCalendar: api.disconnectCalendar,
  hintCalendar: async (id, hint) => void (await api.hintCalendar(id, hint)),
  refreshCalendar: async () => void (await api.refreshCalendar(true)),
  days: async (since) => Object.fromEntries((await api.days(since)).map((d) => [d.day, d])),
  deleteSegment: api.deleteSegment,
  addHighlight: async (day, value) => void (await api.addHighlight(day, value)),
  deleteHighlight: api.deleteHighlight,
  wheel: api.wheel,
  profile: () => api.profile(),
  achievements: api.achievements,
  clearStatistics: api.clearStatistics,
  realId: (id) => id,
};

export const data: Data = inTelegram ? direct : local;
