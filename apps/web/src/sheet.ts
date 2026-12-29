// Расчёты для листа А4: недели сетки и строки «идеал и факт». Без React, чтобы проверять тестами.

import type { Dict } from "./i18n";
import { isoDate } from "./format";
import type { Role, Sheet, SheetDay } from "./types";
import { colorFor, noRoleItems, restItem, type WheelItem } from "./wheel";

export interface Week {
  start: string;
  days: (SheetDay & { future: boolean })[];
}

/** Все дни от start до end по неделям; у дней без записей время пустое. */
export function weeks(s: Pick<Sheet, "start" | "end" | "days">, today: string): Week[] {
  const known = new Map(s.days.map((d) => [d.day, d]));
  const out: Week[] = [];
  // полдень, чтобы перевод часов не сдвинул дату
  for (const d = new Date(`${s.start}T12:00:00`); isoDate(d) <= s.end; d.setDate(d.getDate() + 1)) {
    const day = isoDate(d);
    if (!out.length || out[out.length - 1].days.length === 7) out.push({ start: day, days: [] });
    const found = known.get(day) ?? { day, time: [], highlights: [] };
    out[out.length - 1].days.push({ ...found, future: day > today });
  }
  return out;
}

/** Цвет роли берём по месту в полном списке, чтобы полоски, кольцо и идеал совпадали. */
export function roleColors(roles: Role[]): Map<number, string> {
  return new Map(roles.map((r, i) => [r.id, colorFor(r.color, i)]));
}

export interface IdealRow extends Omit<WheelItem, "emoji"> {
  /** доля 0..1; null — человек не задал */
  ideal: number | null;
}

/** Сумма идеала включённых ролей, %. */
export const idealTotal = (roles: Role[]): number =>
  roles.reduce((sum, r) => sum + (r.status === "on" ? (r.ideal ?? 0) : 0), 0);

/** Роли колеса с идеалом. «Остальное» — то, что осталось до 100%. */
export function idealRows(t: Dict, s: Pick<Sheet, "wheel" | "roles">): IdealRow[] {
  const colors = roleColors(s.roles);
  const ideals = new Map(s.roles.map((r) => [r.id, r.ideal]));
  const percentOf = (n: number | null | undefined) => (n == null ? null : n / 100);
  const rows: IdealRow[] = s.wheel.roles.map((r) => ({
    key: `r${r.role_id}`,
    name: r.name,
    minutes: r.minutes,
    share: r.share,
    color: colors.get(r.role_id) ?? "var(--muted)",
    sleeping: r.sleeping,
    ideal: percentOf(ideals.get(r.role_id)),
  }));
  for (const item of noRoleItems(t, s.wheel)) rows.push({ ...item, ideal: null });
  const rest = restItem(t, s.wheel);
  const left = 100 - idealTotal(s.roles);
  const hasIdeal = rows.some((r) => r.ideal !== null);
  if (rest) rows.push({ ...rest, hint: undefined, ideal: hasIdeal ? percentOf(Math.max(0, left)) : null });
  return rows;
}
