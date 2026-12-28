// Детский вид: шесть картинок поверх обычных категорий. Записи остаются обычными, поэтому
// взрослые видят день ребёнка в своём колесе как раньше.

import type { Dict } from "./i18n";
import type { Role, RoleCategory, Segment, Target } from "./types";

export type ThingId = keyof Dict["kids"]["things"];
type Amount = [keyof Dict["kids"]["amounts"], number];

export interface Thing {
  id: ThingId;
  category: RoleCategory;
  color: string;
  /** три кнопки времени: слово и минуты */
  amounts: [Amount, Amount, Amount];
}

const USUAL: Thing["amounts"] = [["little", 15], ["hour", 60], ["long", 180]];

export const THINGS: Thing[] = [
  { id: "sleep", category: "sleep", color: "#8fa8f5", amounts: [["short", 420], ["usual", 540], ["long", 660]] },
  { id: "school", category: "growth", color: "#f5a25d", amounts: [["little", 60], ["half", 180], ["full", 360]] },
  { id: "games", category: "leisure", color: "#b78cff", amounts: USUAL },
  { id: "sport", category: "body", color: "#7fd0f5", amounts: USUAL },
  { id: "family", category: "life", color: "#ff8fbf", amounts: USUAL },
  { id: "help", category: "home", color: "#7ed6ad", amounts: USUAL },
];

/** Записи дня по картинкам. other — то, чему картинки нет: внесли через бота или в обычном виде. */
export function byThing(segments: Segment[], roles: Role[]): Map<ThingId | "other", Segment[]> {
  const categories = new Map(roles.map((r) => [r.id, r.category]));
  const out = new Map<ThingId | "other", Segment[]>();
  for (const s of segments) {
    const category = s.role_id === null ? s.category : categories.get(s.role_id);
    const id = THINGS.find((x) => x.category === category)?.id ?? "other";
    out.set(id, [...(out.get(id) ?? []), s]);
  }
  return out;
}

export const minutesOf = (segments: Segment[] = []): number => segments.reduce((sum, s) => sum + s.minutes, 0);

/** Сон идёт на роль «Сон», она есть у каждого. Остальное — на категорию с подписью, что это было. */
export function targetOf(thing: Thing, roles: Role[], name: string): Target {
  const sleep = thing.id === "sleep" && roles.find((r) => r.category === "sleep" && r.status !== "off");
  return sleep ? { roleId: sleep.id } : { category: thing.category, note: name };
}

/** Время словами целиком: «3 часа 15 минут». */
export function timeInWords(locale: string, minutes: number): string {
  const part = (value: number, unit: string) =>
    value ? [new Intl.NumberFormat(locale, { style: "unit", unit, unitDisplay: "long" }).format(value)] : [];
  return [...part(Math.floor(minutes / 60), "hour"), ...part(minutes % 60, "minute")].join(" ");
}
