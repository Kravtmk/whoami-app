// Форматирование и разбор минут. Логика совпадает с ботом (apps/bot/bot/texts.py).

export const DAY_MINUTES = 1440;
export const MINUTE_PRESETS = [15, 30, 45, 60, 90, 120, 180, 240, 480];

export function fmtMinutes(total: number): string {
  const h = Math.floor(total / 60);
  const m = total % 60;
  if (h && m) return `${h} ч ${m} мин`;
  if (h) return `${h} ч`;
  return `${m} мин`;
}

/** «90», «1:30», «1ч30», «1ч 30м», «2h», «1.5ч», «45 мин» → минуты; null если не понятно. */
export function parseMinutes(raw: string): number | null {
  const s = raw.trim().toLowerCase().replace(",", ".").replace(/\s+/g, "");
  if (!s) return null;
  let total: number | null = null;
  let m: RegExpMatchArray | null;
  if ((m = s.match(/^(\d{1,4})(?:м|мин|m|min)?$/))) total = Number(m[1]);
  else if ((m = s.match(/^(\d{1,2}):(\d{1,2})$/))) total = Number(m[1]) * 60 + Number(m[2]);
  else if ((m = s.match(/^(\d+(?:\.\d+)?)(?:ч|h|час|часа|часов)$/)))
    total = Math.round(Number(m[1]) * 60);
  else if ((m = s.match(/^(\d{1,2})(?:ч|h)(\d{1,2})(?:м|мин|m|min)?$/)))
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
