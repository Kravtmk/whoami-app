// История роли: что именно делал и сколько. Без React и сети, чтобы проверять тестами.

import type { DayCopy } from "./offline";

export interface Entry {
  id: number;
  day: string;
  minutes: number;
  note: string | null;
}

/** Записи роли с дня since, новые сверху. */
export function roleEntries(days: Record<string, DayCopy>, roleId: number, since: string): Entry[] {
  return Object.keys(days)
    .filter((day) => day >= since)
    .sort()
    .flatMap((day) =>
      days[day].segments
        .filter((s) => s.role_id === roleId)
        .map((s) => ({ id: s.id, day, minutes: s.minutes, note: s.note })),
    )
    .reverse();
}

/** «Грудь, 130 отжиманий» → тема «Грудь» и подробности. Тема — всё до первой запятой. */
export function splitNote(note: string | null): { topic: string; detail: string } {
  const [, topic, detail = ""] = /^([^,]*)(?:,(.*))?$/s.exec(note ?? "")!;
  return { topic: topic.trim(), detail: detail.trim() };
}

/** «Terraform, » — тему подставили, а подробностей не дописали. */
export const cleanNote = (note: string): string => note.trim().replace(/[\s,]+$/, "");

export interface Topic {
  /** пусто — записи без подписи */
  name: string;
  minutes: number;
}

/** Минуты по темам, больше — выше, без подписи — последними. Большие и маленькие буквы не различаем. */
export function byTopic(entries: Entry[]): Topic[] {
  const topics = new Map<string, Topic>();
  for (const e of entries) {
    const name = splitNote(e.note).topic;
    const known = topics.get(name.toLowerCase());
    if (known) known.minutes += e.minutes;
    // записи идут от новых к старым: пишем тему так, как в последний раз
    else topics.set(name.toLowerCase(), { name, minutes: e.minutes });
  }
  return [...topics.values()].sort((a, b) => Number(!a.name) - Number(!b.name) || b.minutes - a.minutes);
}

/** Последние разные темы: их предлагаем подставить. */
export function recentTopics(entries: Entry[], count = 3): string[] {
  const seen = new Map<string, string>();
  for (const e of entries) {
    const { topic } = splitNote(e.note);
    if (topic && !seen.has(topic.toLowerCase())) seen.set(topic.toLowerCase(), topic);
  }
  return [...seen.values()].slice(0, count);
}
