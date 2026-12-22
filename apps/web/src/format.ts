import type { Dict } from "./i18n";

// Форматирование и разбор минут. Логика совпадает с ботом (apps/bot/bot/texts.py).

export const DAY_MINUTES = 1440;
export const MINUTE_PRESETS = [15, 30, 45, 60, 90, 120, 180, 240, 480];

export function fmtMinutes(t: Dict, total: number): string {
  const h = Math.floor(total / 60);
  const m = total % 60;
  if (h && m) return `${h} ${t.hours} ${m} ${t.minutes}`;
  if (h) return `${h} ${t.hours}`;
  return `${m} ${t.minutes}`;
}

// Понимаем все языки сразу. Пробелы к этому моменту убраны.
const H = "(?:час[а-я]*|ч|hours?|hrs?|h|or[ae])";
const M = "(?:мин[а-я]*|м|minut(?:es?|[oi])|mins?|m)";
const ONLY_MINUTES = new RegExp(`^(\\d{1,4})${M}?$`);
const ONLY_HOURS = new RegExp(`^(\\d+(?:\\.\\d+)?)${H}$`);
const HOURS_MINUTES = new RegExp(`^(\\d{1,2})${H}(\\d{1,2})${M}?$`);

/** «90», «1:30», «1ч30», «2 hours», «1 ora 15», «1.5h», «45 мин» → минуты; null если не понятно. */
export function parseMinutes(raw: string): number | null {
  const s = raw.trim().toLowerCase().replace(",", ".").replace(/\s+/g, "");
  if (!s) return null;
  let total: number | null = null;
  let m: RegExpMatchArray | null;
  if ((m = s.match(ONLY_MINUTES))) total = Number(m[1]);
  else if ((m = s.match(/^(\d{1,2}):(\d{1,2})$/))) total = Number(m[1]) * 60 + Number(m[2]);
  else if ((m = s.match(ONLY_HOURS)))
    total = Math.round(Number(m[1]) * 60);
  else if ((m = s.match(HOURS_MINUTES)))
    total = Number(m[1]) * 60 + Number(m[2]);
  if (total === null || total <= 0 || total > DAY_MINUTES) return null;
  return total;
}

export function percent(share: number): string {
  const p = share * 100;
  if (p > 0 && p < 1) return "<1%";
  return `${Math.round(p)}%`;
}

export function isoDate(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}
