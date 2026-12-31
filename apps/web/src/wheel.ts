// Геометрия кольцевой диаграммы без библиотек.

import { CATEGORY_EMOJI, roleEmojis } from "./emoji";
import type { Dict } from "./i18n";
import { CATEGORIES, CATEGORY_COLOR, type RoleCategory, type Segment, type Wheel, type WheelRole } from "./types";

// Цвета ролей берутся из темы: переменные --c1..--c8 в styles.css.
export const PALETTE = Array.from({ length: 8 }, (_, i) => `var(--c${i + 1})`);

export interface Slice {
  key: number | string;
  value: number;
  color: string;
}

export interface Arc extends Slice {
  path: string;
}

function point(cx: number, cy: number, r: number, angle: number): [number, number] {
  return [cx + r * Math.sin(angle), cy - r * Math.cos(angle)];
}

/**
 * Дуги кольца от 12 часов по часовой стрелке. Нулевые доли пропускаются.
 * full — сколько минут в полном круге; если дуг меньше, в кольце остаётся просвет.
 */
export function arcs(slices: Slice[], cx: number, cy: number, r: number, inner: number, full = 0): Arc[] {
  const total = Math.max(full, slices.reduce((s, x) => s + x.value, 0));
  if (total <= 0) return [];
  const out: Arc[] = [];
  let a0 = 0;
  for (const s of slices) {
    if (s.value <= 0) continue;
    // полный круг одной дугой не рисуется: чуть меньше 2π
    const sweep = Math.min((s.value / total) * 2 * Math.PI, 2 * Math.PI - 1e-4);
    const a1 = a0 + sweep;
    const large = sweep > Math.PI ? 1 : 0;
    const [x0, y0] = point(cx, cy, r, a0);
    const [x1, y1] = point(cx, cy, r, a1);
    const [x2, y2] = point(cx, cy, inner, a1);
    const [x3, y3] = point(cx, cy, inner, a0);
    const f = (n: number) => n.toFixed(3);
    const path =
      `M${f(x0)} ${f(y0)} A${r} ${r} 0 ${large} 1 ${f(x1)} ${f(y1)} ` +
      `L${f(x2)} ${f(y2)} A${inner} ${inner} 0 ${large} 0 ${f(x3)} ${f(y3)} Z`;
    out.push({ ...s, path });
    a0 = a1;
  }
  return out;
}

export function colorFor(color: string | null, index: number): string {
  return color ?? PALETTE[index % PALETTE.length];
}

/** Строка легенды колеса: роль или категория. */
export interface WheelItem {
  key: string;
  name: string;
  minutes: number;
  share: number;
  color: string;
  /** пусто у «Остального» */
  emoji: string;
  sleeping: boolean;
  /** у ролей: по нему открывается история */
  roleId?: number;
  /** для категорий: что в неё вошло */
  hint?: string;
}

export function byRoles(roles: WheelRole[]): WheelItem[] {
  const emojis = roleEmojis(roles.map((r) => ({ ...r, id: r.role_id })));
  return roles.map((r, i) => ({
    key: `r${r.role_id}`,
    roleId: r.role_id,
    name: r.name,
    minutes: r.minutes,
    share: r.share,
    color: colorFor(r.color, i),
    emoji: emojis.get(r.role_id)!,
    sleeping: r.sleeping,
  }));
}

/** Время без роли бледнее: рядом роль может быть того же цвета, что и категория. */
export const noRoleColor = (cat: RoleCategory) => `color-mix(in srgb, ${CATEGORY_COLOR[cat]} 55%, var(--card))`;

export const segmentName = (t: Dict, s: Pick<Segment, "role_name" | "category">): string =>
  s.role_name ?? (s.category ? t.category[s.category] : "");

/** Время без роли: по куску на категорию, стоит после ролей. */
export function noRoleItems(t: Dict, w: Pick<Wheel, "no_role">): WheelItem[] {
  return CATEGORIES.flatMap((cat) =>
    (w.no_role ?? [])
      .filter((x) => x.category === cat)
      .map((x) => ({
        key: `n${cat}`,
        name: t.wheel.withoutRole(t.category[cat]),
        minutes: x.minutes,
        share: x.share,
        color: noRoleColor(cat),
        emoji: CATEGORY_EMOJI[cat],
        sleeping: false,
      })),
  );
}

/** Сумма минут по категориям. Категория «спит», если времени в ней нет. */
export function byCategories(t: Dict, { roles, no_role = [] }: Pick<Wheel, "roles" | "no_role">): WheelItem[] {
  return CATEGORIES
    .map((cat) => {
      const rs = roles.filter((r) => r.category === cat);
      const extra = no_role.filter((x) => x.category === cat);
      const all = [...rs, ...extra];
      const minutes = all.reduce((s, x) => s + x.minutes, 0);
      const names = [rs.map((r) => r.name).join(", "), extra.length ? t.wheel.noRole : ""].filter(Boolean).join(" · ");
      return {
        key: `c${cat}`,
        name: t.category[cat],
        minutes,
        share: all.reduce((s, x) => s + x.share, 0),
        color: CATEGORY_COLOR[cat],
        emoji: CATEGORY_EMOJI[cat],
        sleeping: minutes === 0,
        // «Сон» под «Сон» не повторяем
        hint: names === t.category[cat] ? undefined : names,
        count: all.length,
      };
    })
    .filter((c) => c.count > 0)
    .map(({ count: _count, ...c }) => c);
}

/** Остаток суток. Это не роль: считается сам, поэтому серый и всегда последний. */
export function restItem(t: Dict, w: Wheel): WheelItem | null {
  if (w.rest_minutes <= 0) return null;
  return {
    key: "rest",
    name: t.rest,
    minutes: w.rest_minutes,
    share: w.rest_share,
    color: "color-mix(in srgb, var(--muted) 35%, transparent)",
    emoji: "",
    sleeping: false,
    hint: t.wheel.notLogged,
  };
}
