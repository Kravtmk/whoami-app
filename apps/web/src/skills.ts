// Тексты результатов тестов.

import type { Dict } from "./i18n";
import type { SkillItem, SkillTest } from "./types";

export function fmtShare(t: Dict, share: number): string {
  // редкие навыки округляем до сотых: 0,15% и 0,01% различаются в разы
  const n = share < 1 ? Math.round(share * 100) / 100 : Math.round(share);
  return `${String(n).replace(".", t.decimal)}%`;
}

/** Доля пункта; «≈» — оценка без источника, null — доля неизвестна. */
export function itemShare(t: Dict, i: Pick<SkillItem, "share" | "source">): string | null {
  if (i.share === null) return null;
  return (i.source ? "" : "≈\u00a0") + fmtShare(t, i.share);
}

/** Подряд идущие пункты одной подгруппы, в порядке файла. */
export function byGroup(items: SkillItem[]): { name: string; items: SkillItem[] }[] {
  const groups: { name: string; items: SkillItem[] }[] = [];
  for (const i of items) {
    const last = groups.at(-1);
    if (last?.name === i.group) last.items.push(i);
    else groups.push({ name: i.group, items: [i] });
  }
  return groups;
}

/** Подпись свёрнутой подгруппы: лучшая ступень. Пункты в ней идут от лёгкого к трудному. */
export function groupSummary(
  t: Dict,
  kind: SkillTest["kind"],
  items: SkillItem[],
): { text: string; share: string | null } {
  const answered = items.filter((i) => i.status !== null);
  if (!answered.length) return { text: t.tests.items(items.length), share: null };
  if (kind === "checklist")
    return { text: t.tests.yesOf(answered.filter((i) => i.status !== "no").length, answered.length), share: null };
  const proven = answered.filter((i) => i.status === "proven").at(-1);
  const best = proven ?? answered.filter((i) => i.status === "claimed").at(-1);
  if (!best) return { text: t.tests.noneYet, share: null };
  const label = proven ? t.tests.proven : kind === "scale" ? t.tests.yes : t.tests.claimed;
  return { text: `${label}: ${best.title}`, share: itemShare(t, best) };
}

export interface ResultLine {
  label: string;
  text: string;
  share: string | null;
}

/** Итог теста: к какой доле людей относишься. Пусто, если ответов ещё нет. */
export function resultLines(t: Dict, test: SkillTest): ResultLine[] {
  const answered = test.items.filter((i) => i.status !== null);
  if (!answered.length) return [];
  if (test.kind === "checklist") {
    const yes = answered.filter((i) => i.status !== "no").length;
    return [{ label: t.tests.yes, text: t.tests.answered(yes, answered.length), share: null }];
  }
  const find = (id: string | null): SkillItem | undefined => test.items.find((i) => i.id === id);
  const proven = find(test.best_proven);
  const claimed = find(test.best_claimed);
  if (test.kind === "scale")
    return [claimed ? { label: t.tests.yes, text: claimed.title, share: itemShare(t, claimed) } : { label: t.tests.yes, text: t.tests.nothingYet, share: null }];
  const lines: ResultLine[] = [];
  lines.push(
    proven
      ? { label: t.tests.proven, text: proven.title, share: itemShare(t, proven) }
      : { label: t.tests.proven, text: t.tests.nothingYet, share: null },
  );
  if (claimed) lines.push({ label: t.tests.claimed, text: claimed.title, share: itemShare(t, claimed) });
  return lines;
}
