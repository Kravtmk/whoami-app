// Чистая логика работы без сервера: копия данных + очередь изменений = то, что видит человек.
// Здесь нет ни сети, ни хранилища, поэтому всё проверяется тестами. Хранит и отправляет store.ts.

import { DAY_MINUTES } from "./format";
import type { Calendar, Day, Highlight, Period, PlanEvent, Role, RoleCategory, Segment, SheetPeriod, Wheel, WheelCategory, WheelRole } from "./types";

export type DayCopy = Pick<Day, "segments" | "highlights">;

/** Последнее, что ответил сервер. Очередь поверх него накладывает applyOps. */
export interface Snapshot {
  /** с какого дня есть копия; что раньше — знает только сервер */
  since: string;
  roles: Role[];
  days: Record<string, DayCopy>;
  /** план из календаря; в копиях, сохранённых до 0.17, поля нет */
  calendar?: Calendar;
}

export type RoleChange = Partial<Pick<Role, "name" | "status" | "category" | "emoji" | "ideal">>;

/**
 * Одно изменение. Записи, которых сервер ещё не видел, носят временный отрицательный номер tempId;
 * после отправки его везде заменяет настоящий.
 */
export type Change =
  | { kind: "role.add"; tempId: number; name: string; category: RoleCategory }
  | { kind: "role.patch"; roleId: number; change: RoleChange }
  | { kind: "role.delete"; roleId: number }
  | ({ kind: "segment.add"; tempId: number; day: string; minutes: number; note?: string } & (
      | { roleId: number; roleName: string }
      | { category: RoleCategory }
    ))
  | { kind: "segment.note"; day: string; segmentId: number; note: string }
  | { kind: "segment.delete"; day: string; segmentId: number }
  | ({ kind: "event.done"; tempId: number; day: string; eventId: number; title: string; start: number; minutes: number } & (
      | { roleId: number; roleName: string }
      | { category: RoleCategory }
    ))
  | { kind: "event.skip" | "event.reset"; day: string; eventId: number }
  | { kind: "highlight.add"; tempId: number; day: string; text: string }
  | { kind: "highlight.delete"; day: string; highlightId: number };

export type Op = Change & {
  /** уходит на сервер как client_id: по нему повтор не создаёт вторую запись */
  id: string;
  /** уже пробовали отправить: сервер мог принять, даже если ответ не дошёл */
  sent?: boolean;
  /** сколько раз сервер ответил своей ошибкой */
  tries?: number;
  /** почему сервер не принял (для отклонённых) */
  error?: string;
};

/** Порядок сервера (sort, id); новые, ещё без настоящего номера, идут последними. */
function byOrder(a: Role, b: Role): number {
  if (a.sort !== b.sort) return a.sort - b.sort;
  if (a.id < 0 !== b.id < 0) return a.id < 0 ? 1 : -1;
  return a.id < 0 ? b.id - a.id : a.id - b.id;
}

export function applyOps(base: Snapshot, ops: Op[]): Snapshot {
  let roles = base.roles;
  const days = { ...base.days };
  const change = (day: string, fn: (d: DayCopy) => DayCopy) => {
    days[day] = fn(days[day] ?? { segments: [], highlights: [] });
  };
  let events = base.calendar?.events ?? [];
  /** У события один отрезок: прежний убираем, даже если сейчас добавим новый. */
  const answer = (day: string, id: number, next: Partial<PlanEvent>) => {
    const old = events.find((e) => e.id === id)?.segment_id ?? null;
    if (old !== null) change(day, (d) => ({ ...d, segments: d.segments.filter((s) => s.id !== old) }));
    events = events.map((e) => (e.id === id ? { ...e, skipped: false, segment_id: null, ...next } : e));
  };
  for (const op of ops) {
    switch (op.kind) {
      case "role.add":
        roles = [
          ...roles,
          { id: op.tempId, name: op.name, category: op.category, status: "on", color: null, sort: 0, ideal: null },
        ];
        break;
      case "role.patch":
        roles = roles.map((r) => (r.id === op.roleId ? { ...r, ...op.change } : r));
        break;
      case "role.delete":
        roles = roles.filter((r) => r.id !== op.roleId);
        break;
      case "segment.add": {
        const s: Segment = {
          id: op.tempId, minutes: op.minutes, source: "web", note: op.note ?? null,
          ...("roleId" in op
            ? { role_id: op.roleId, role_name: op.roleName, category: null }
            : { role_id: null, role_name: null, category: op.category }),
        };
        change(op.day, (d) => ({ ...d, segments: [...d.segments, s] }));
        break;
      }
      case "segment.note":
        change(op.day, (d) => ({
          ...d, segments: d.segments.map((s) => (s.id === op.segmentId ? { ...s, note: op.note || null } : s)),
        }));
        break;
      case "segment.delete":
        change(op.day, (d) => ({ ...d, segments: d.segments.filter((s) => s.id !== op.segmentId) }));
        // событие без отрезка снова ждёт ответа
        events = events.map((e) => (e.segment_id === op.segmentId ? { ...e, segment_id: null } : e));
        break;
      case "event.done": {
        const what = "roleId" in op
          ? { role_id: op.roleId, category: null }
          : { role_id: null, category: op.category };
        answer(op.day, op.eventId, { segment_id: op.tempId, ...what });
        const s: Segment = {
          id: op.tempId, minutes: op.minutes, start_min: op.start, source: "web", note: op.title || null,
          role_name: "roleId" in op ? op.roleName : null, ...what,
        };
        change(op.day, (d) => ({ ...d, segments: [...d.segments, s] }));
        break;
      }
      case "event.skip":
      case "event.reset":
        answer(op.day, op.eventId, { skipped: op.kind === "event.skip" });
        break;
      case "highlight.add": {
        const h: Highlight = { id: op.tempId, text: op.text, role_id: null };
        change(op.day, (d) => ({ ...d, highlights: [...d.highlights, h] }));
        break;
      }
      case "highlight.delete":
        change(op.day, (d) => ({ ...d, highlights: d.highlights.filter((h) => h.id !== op.highlightId) }));
        break;
    }
  }
  return { since: base.since, roles: [...roles].sort(byOrder), days, calendar: base.calendar && { ...base.calendar, events } };
}

/** Во всех изменениях меняет временный номер на настоящий. */
export function replaceId(ops: Op[], tempId: number, id: number): Op[] {
  return ops.map((op) => {
    if ("roleId" in op && op.roleId === tempId) return { ...op, roleId: id };
    if ("segmentId" in op && op.segmentId === tempId) return { ...op, segmentId: id };
    if ("highlightId" in op && op.highlightId === tempId) return { ...op, highlightId: id };
    return op;
  });
}

/** Убрать ещё не отправленную запись можно прямо из очереди; иначе null — нужно отдельное удаление. */
export function dropUnsent(ops: Op[], tempId: number): Op[] | null {
  const add = ops.find((op) => "tempId" in op && op.tempId === tempId);
  if (!add || add.sent) return null;
  return ops.filter((op) => op !== add && !(op.kind === "role.patch" && op.roleId === tempId));
}

/** Подписать ещё не отправленную запись можно прямо в очереди; иначе null — нужно отдельное изменение. */
export function noteUnsent(ops: Op[], tempId: number, note: string): Op[] | null {
  const add = ops.find((op) => op.kind === "segment.add" && op.tempId === tempId);
  if (!add || add.sent) return null;
  return ops.map((op) => (op === add ? ({ ...op, note: note || undefined } as Op) : op));
}

export function dayView(userId: number, day: string, view: Snapshot): Day {
  const { segments, highlights } = view.days[day] ?? { segments: [], highlights: [] };
  const names = new Map(view.roles.map((r) => [r.id, r.name]));
  const tracked = segments.reduce((sum, s) => sum + s.minutes, 0);
  return {
    user_id: userId,
    day,
    tracked_minutes: tracked,
    unaccounted_minutes: Math.max(0, DAY_MINUTES - tracked),
    segments: segments.map((s) => (s.role_id === null ? s : { ...s, role_name: names.get(s.role_id) ?? s.role_name })),
    highlights,
  };
}

export function roleHasTime(view: Snapshot, roleId: number): boolean {
  return Object.values(view.days).some((d) => d.segments.some((s) => s.role_id === roleId));
}

const DAY_MS = 86_400_000;
// считаем в UTC: там в сутках всегда 24 часа
const iso = (ms: number) => new Date(ms).toISOString().slice(0, 10);

/** Границы периода включительно, неделя с понедельника. Как period_bounds в api/app/services.py. */
export function periodBounds(period: Period | SheetPeriod, date: string): [string, string] {
  const [y, m] = date.split("-").map(Number);
  if (period === "day") return [date, date];
  if (period === "week" || period === "12weeks") {
    const at = Date.parse(date);
    const monday = at - ((new Date(at).getUTCDay() + 6) % 7) * DAY_MS;
    // 12 недель: эта и 11 перед ней
    return [iso(period === "week" ? monday : monday - 77 * DAY_MS), iso(monday + 6 * DAY_MS)];
  }
  if (period === "month") return [iso(Date.UTC(y, m - 1, 1)), iso(Date.UTC(y, m, 0))];
  return [`${date.slice(0, 4)}-01-01`, `${date.slice(0, 4)}-12-31`];
}

/** Колесо по копии. Те же правила, что build_wheel в api/app/services.py. null — период раньше копии. */
export function wheelView(userId: number, period: Period, date: string, view: Snapshot): Wheel | null {
  const [start, end] = periodBounds(period, date);
  if (start < view.since) return null;

  const minutes = new Map<number, number>();
  const noRole = new Map<RoleCategory, number>();
  let tracked = 0;
  let counted = 0;
  for (const [day, { segments }] of Object.entries(view.days)) {
    if (day < start || day > end || segments.length === 0) continue;
    counted++;
    for (const s of segments) {
      if (s.role_id !== null) minutes.set(s.role_id, (minutes.get(s.role_id) ?? 0) + s.minutes);
      else if (s.category) noRole.set(s.category, (noRole.get(s.category) ?? 0) + s.minutes);
      tracked += s.minutes;
    }
  }
  if (period === "day") counted = 1;

  const days = Math.round((Date.parse(end) - Date.parse(start)) / DAY_MS) + 1;
  const full = counted * DAY_MINUTES;
  const of = (part: number, whole: number) => (whole ? Math.round((part / whole) * 1e4) / 1e4 : 0);
  const roles: WheelRole[] = view.roles
    .filter((r) => r.status === "on")
    .map((r) => {
      const m = minutes.get(r.id) ?? 0;
      return {
        role_id: r.id, name: r.name, category: r.category, color: r.color, emoji: r.emoji, minutes: m,
        share: of(m, full),
        share_of_tracked: of(m, tracked),
        share_of_period: of(m, days * DAY_MINUTES),
        sleeping: m === 0,
      };
    });
  const no_role: WheelCategory[] = [...noRole].map(([category, m]) => ({ category, minutes: m, share: of(m, full) }));
  const rest = Math.max(0, full - tracked);
  return {
    user_id: userId, period, start, end, days,
    period_minutes: days * DAY_MINUTES,
    tracked_minutes: tracked,
    unaccounted_minutes: Math.max(0, days * DAY_MINUTES - tracked),
    counted_days: counted,
    rest_minutes: rest,
    rest_share: of(rest, full),
    outside_wheel_minutes: tracked - [...roles, ...no_role].reduce((sum, x) => sum + x.minutes, 0),
    roles,
    no_role,
  };
}
