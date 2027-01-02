// План из календаря рядом с фактом. Без React и сети, чтобы проверять тестами.

import { DAY_MINUTES } from "./format";
import type { DayCopy } from "./offline";
import type { PlanEvent, RoleCategory, Segment } from "./types";

/** 510 → «08:30»; конец суток — «24:00». */
export const clock = (min: number): string =>
  `${String(Math.floor(min / 60)).padStart(2, "0")}:${String(min % 60).padStart(2, "0")}`;

export const span = (start: number, end: number): string => `${clock(start)}–${clock(end)}`;

/** Для поля времени: 24:00 в нём не бывает. */
export const inputTime = (min: number): string => clock(min % DAY_MINUTES);

/** «Начал» и «закончил» из полей времени; полночь в конце — это конец суток. null — конец не позже начала. */
export function parseSpan(from: string, to: string): { start: number; minutes: number } | null {
  const min = (s: string) => {
    const m = /^(\d{1,2}):(\d{2})/.exec(s);
    return m ? Number(m[1]) * 60 + Number(m[2]) : NaN;
  };
  const start = min(from);
  const minutes = (min(to) || (to ? DAY_MINUTES : NaN)) - start;
  return minutes > 0 ? { start, minutes } : null;
}

export interface Now {
  day: string;
  minute: number;
}

export const isPast = (e: PlanEvent, now: Now): boolean =>
  e.day < now.day || (e.day === now.day && e.end_min <= now.minute);

export const isAnswered = (e: PlanEvent): boolean => e.skipped || e.segment_id !== null;

/** О чём спросить: уже закончилось, а ответа нет. */
export const toAsk = (events: PlanEvent[], now: Now): PlanEvent[] =>
  events.filter((e) => !isAnswered(e) && isPast(e, now));

export interface Lane {
  /** место среди тех, с кем пересекается, и сколько их */
  lane: number;
  lanes: number;
}

/** Пересекающиеся события встают рядом, а не друг на друга. */
export function withLanes<T extends { start: number; end: number }>(items: T[]): (T & Lane)[] {
  const out: (T & Lane)[] = [];
  let group: (T & Lane)[] = [];
  let ends: number[] = [];
  const close = () => {
    for (const x of group) x.lanes = ends.length;
    out.push(...group);
    group = [];
    ends = [];
  };
  for (const x of [...items].sort((a, b) => a.start - b.start || b.end - a.end)) {
    if (ends.length > 0 && Math.max(...ends) <= x.start) close();
    const free = ends.findIndex((end) => end <= x.start);
    const lane = free < 0 ? ends.length : free;
    ends[lane] = x.end;
    group.push({ ...x, lane, lanes: 1 });
  }
  close();
  return out;
}

/** Какие часы показать: обычно с 7 до 22, раньше и позже — если там что-то есть. */
export function hoursShown(items: { start: number; end: number }[]): [number, number] {
  return [
    Math.min(7, ...items.map((x) => Math.floor(x.start / 60))),
    Math.max(22, ...items.map((x) => Math.ceil(x.end / 60))),
  ];
}

/* ---------- неделя ---------- */

type Target = { role_id: number | null; category?: RoleCategory | null };
const keyOf = (x: Target) => (x.role_id !== null ? `r${x.role_id}` : x.category ? `c${x.category}` : "");

export interface WeekRow extends Target {
  key: string;
  planned: number;
  fact: number;
}

export type Difference = { day: string; start: number; title: string; target: Target } & (
  | { kind: "skipped" | "extra"; minutes: number }
  | { kind: "moved"; fact: [number, number]; plan: [number, number] }
  | { kind: "longer" | "shorter"; fact: number; plan: number }
  | { kind: "unanswered" }
);

/**
 * Неделя по ролям, у которых был план. Факт — всё время этих ролей, вместе с внесённым руками.
 * Роли без плана (например, «Сон») сюда не входят: сравнивать не с чем.
 */
export function weekPlan(
  days: Record<string, DayCopy>, events: PlanEvent[], start: string, end: string, now: Now,
): { rows: WeekRow[]; differences: Difference[] } {
  const inside = (day: string) => day >= start && day <= end;
  const rows = new Map<string, WeekRow>();
  const differences: Difference[] = [];
  const segments = new Map<number, Segment>();
  const week = Object.keys(days).filter(inside);
  for (const day of week) for (const s of days[day].segments) segments.set(s.id, s);

  const planned = events.filter((e) => inside(e.day));
  const fromPlan = new Set<number>();
  for (const e of planned) {
    const { role_id, category, day, title } = e;
    const target = { role_id, category };
    const row = rows.get(keyOf(e)) ?? { key: keyOf(e), ...target, planned: 0, fact: 0 };
    rows.set(row.key, row);
    const length = e.end_min - e.start_min;
    row.planned += length;
    const at = { day, start: e.start_min, title, target };
    const s = e.segment_id === null ? undefined : segments.get(e.segment_id);
    if (s) {
      fromPlan.add(s.id);
      const from = s.start_min ?? e.start_min;
      if (s.minutes !== length)
        differences.push({ ...at, kind: s.minutes > length ? "longer" : "shorter", fact: s.minutes, plan: length });
      else if (from !== e.start_min)
        differences.push({ ...at, kind: "moved", fact: [from, from + s.minutes], plan: [e.start_min, e.end_min] });
    } else if (e.skipped) differences.push({ ...at, kind: "skipped", minutes: length });
    else if (isPast(e, now)) differences.push({ ...at, kind: "unanswered" });
  }
  for (const day of week)
    for (const s of days[day].segments) {
      const row = rows.get(keyOf(s));
      if (!row) continue;
      row.fact += s.minutes;
      if (!fromPlan.has(s.id))
        differences.push({
          day, start: s.start_min ?? DAY_MINUTES, title: s.note ?? "", kind: "extra", minutes: s.minutes,
          target: { role_id: s.role_id, category: s.category },
        });
    }
  return {
    rows: [...rows.values()].sort((a, b) => Number(!a.key) - Number(!b.key) || b.planned - a.planned),
    // новые дни сверху, внутри дня по времени
    differences: differences.sort((a, b) => b.day.localeCompare(a.day) || a.start - b.start),
  };
}
