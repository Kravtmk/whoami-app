// Подписи внутри широкого кольца профиля: что влезает в сектор, а что остаётся только в списке под ним.
// Размеры в координатах круга с центром 160,160. Ширина текста оценивается, поэтому DOM не нужен.

import { percent } from "./format";
import type { WheelItem } from "./wheel";

export const RING = { outer: 158, inner: 104 };
const MID = (RING.outer + RING.inner) / 2;
const SIZES = [16, 14, 12];
const GAP = 2.5;
/** строка не длиннее дуги в 140°: дальше её не прочесть, не наклоняя голову */
const MAX_TURN = (140 * Math.PI) / 180;

export interface CurvedLine {
  text: string;
  size: number;
  /** дуга, по середине которой идёт текст */
  path: string;
}

export interface RingLabel {
  item: WheelItem;
  /** name — имя и процент по дуге, short — эмодзи и процент, mark — метка на краю, none — только список */
  kind: "name" | "short" | "mark" | "none";
  lines: CurvedLine[];
  x: number;
  y: number;
}

/** Ширина жирного текста с запасом. */
export function textWidth(text: string, size: number): number {
  let w = 0;
  for (const { segment: ch } of new Intl.Segmenter(undefined, { granularity: "grapheme" }).segment(text)) {
    if (/\p{Extended_Pictographic}/u.test(ch)) w += 1.35;
    else if (/[\s.,:;'’|!iljI()-]/.test(ch)) w += 0.34;
    else if (/[%@mwMWжшщюмыфЖШЩЮМЫФД]/.test(ch)) w += 0.94;
    else if (/\p{Lu}/u.test(ch)) w += 0.76;
    else w += 0.64;
  }
  return w * size;
}

/** Имя одной строкой и, если есть где разделить, двумя примерно равными: «Время / с Женой», «Video / Content». */
export function splits(name: string): string[][] {
  const cuts = [...name.matchAll(/\s+|(?<=\p{Ll})(?=\p{Lu})/gu)].map((m) => [
    name.slice(0, m.index),
    name.slice(m.index + m[0].length),
  ]);
  const longest = (lines: string[]) => Math.max(...lines.map((l) => textWidth(l, 1)));
  cuts.sort((a, b) => longest(a) - longest(b));
  return cuts.length ? [[name], cuts[0]] : [[name]];
}

const at = (r: number, a: number) => `${(160 + r * Math.sin(a)).toFixed(2)} ${(160 - r * Math.cos(a)).toFixed(2)}`;

function curved(texts: string[], size: number, mid: number, sweep: number): CurvedLine[] | null {
  // в нижней половине строки идут в другую сторону, чтобы не читать вверх ногами
  const low = Math.cos(mid) < 0;
  const height = texts.length * size + (texts.length - 1) * GAP;
  if (height > RING.outer - RING.inner - 6) return null;
  const out: CurvedLine[] = [];
  let edge = low ? MID - height / 2 : MID + height / 2;
  for (const text of texts) {
    const r = low ? edge + size * 0.82 : edge - size * 0.82;
    // самое узкое место строки — её внутренний край
    const room = Math.min(sweep, MAX_TURN) * (low ? edge : edge - size) - 6;
    if (textWidth(text, size) > room) return null;
    const half = Math.min(sweep / 2 + 0.05, MAX_TURN / 2 + 0.1);
    const [a, b] = low ? [mid + half, mid - half] : [mid - half, mid + half];
    out.push({ text, size, path: `M${at(r, a)} A${r.toFixed(2)} ${r.toFixed(2)} 0 0 ${low ? 0 : 1} ${at(r, b)}` });
    edge += (low ? 1 : -1) * (size + GAP);
  }
  return out;
}

/** Подписи по порядку секторов. full — сколько минут в полном круге, как в arcs. */
export function ringLabels(items: WheelItem[], full: number): RingLabel[] {
  const total = Math.max(full, items.reduce((s, i) => s + i.minutes, 0));
  const marks: number[] = [];
  let start = 0;
  return items.filter((i) => i.minutes > 0).map((item) => {
    const sweep = (item.minutes / total) * 2 * Math.PI;
    const mid = start + sweep / 2;
    start += sweep;
    const spot = (r: number) => ({ x: 160 + r * Math.sin(mid), y: 160 - r * Math.cos(mid) });
    const share = [item.emoji, percent(item.share)].filter(Boolean).join(" ");
    for (const size of SIZES)
      for (const name of splits(item.name)) {
        const lines = curved([...name, share], size, mid, sweep);
        if (lines) return { item, kind: "name", lines, ...spot(MID) };
      }
    if (sweep * MID >= 36) return { item, kind: "short", lines: [], ...spot(MID) };
    // метки соседних крошечных секторов не должны налезать друг на друга
    const free = marks.every((m) => {
      const d = Math.abs(m - mid);
      return Math.min(d, 2 * Math.PI - d) > 0.17;
    });
    if (!item.emoji || !free) return { item, kind: "none", lines: [], ...spot(MID) };
    marks.push(mid);
    return { item, kind: "mark", lines: [], ...spot(164) };
  });
}
