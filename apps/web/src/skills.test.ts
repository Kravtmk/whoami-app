import { describe, expect, it } from "vitest";
import { byGroup, byTest, fmtShare, groupSummary, resultLines } from "./skills";
import { DICTS } from "./i18n";
import type { ProfileSkill, SkillItem, SkillStatus, SkillTest } from "./types";

const { ru, en } = DICTS;

const item = (id: string, share: number | null, status: SkillStatus | null): SkillItem => ({
  id, title: id, share, status, source: null, note: "", group: "", pick: false, reach: null, updated_at: null,
});
const test = (kind: SkillTest["kind"], items: SkillItem[], proven: string | null, claimed: string | null): SkillTest => ({
  id: "t", title: "t", category: "body", kind, about: "", items, best_proven: proven, best_claimed: claimed,
});

describe("fmtShare", () => {
  it("rounds, keeps digits below 1%", () => {
    expect(fmtShare(ru, 46.2)).toBe("46%");
    expect(fmtShare(ru, 0.35)).toBe("0,35%");
    expect(fmtShare(en, 0.35)).toBe("0.35%");
    expect(fmtShare(ru, 0.01)).toBe("0,01%");
  });
});

describe("byGroup", () => {
  it("keeps the file order", () => {
    const items = [item("a", 1, null), { ...item("b", 1, null), group: "Бег" }, { ...item("c", 1, null), group: "Бег" }];
    expect(byGroup(items).map((g) => [g.name, g.items.map((i) => i.id)])).toEqual([["", ["a"]], ["Бег", ["b", "c"]]]);
    expect(byGroup([])).toEqual([]);
  });
});

describe("groupSummary", () => {
  it("shows the hardest proven step, then claimed", () => {
    const a = item("a", 50, "proven");
    const b = item("b", 10, "claimed");
    expect(groupSummary(ru, "ladder", [a, b])).toEqual({ text: "Проверено: a", share: "≈\u00a050%" });
    expect(groupSummary(ru, "ladder", [b])).toEqual({ text: "На словах: b", share: "≈\u00a010%" });
    expect(groupSummary(ru, "ladder", [item("a", 50, "no")]).text).toBe("Пока нет");
    expect(groupSummary(ru, "ladder", [item("a", 50, null)]).text).toBe("Пунктов: 1");
    expect(groupSummary(ru, "checklist", [b, item("c", 1, "no")]).text).toBe("Да: 1 из 2");
  });
});

describe("resultLines", () => {
  it("is empty without answers", () => {
    expect(resultLines(ru, test("ladder", [item("a", 50, null)], null, null))).toEqual([]);
  });

  it("separates proven and claimed", () => {
    const t = test("ladder", [item("a", 50, "proven"), item("b", 10, "claimed")], "a", "b");
    expect(resultLines(ru, t).map((l) => [l.label, l.text, l.share])).toEqual([
      ["Проверено", "a", "≈\u00a050%"],
      ["На словах", "b", "≈\u00a010%"],
    ]);
  });

  it("says so when nothing is proven", () => {
    const t = test("ladder", [item("a", 50, "no")], null, null);
    expect(resultLines(ru, t)[0].text).toBe("пока ничего");
  });

  it("shows no share when it is unknown", () => {
    const t = test("ladder", [item("a", null, "proven")], "a", null);
    expect(resultLines(ru, t)[0]).toEqual({ label: "Проверено", text: "a", share: null });
  });

  it("shows the chosen group of each part", () => {
    const home = [{ ...item("a", 19, "claimed"), group: "Семья", pick: true }, { ...item("b", 81, null), group: "Семья", pick: true }];
    const own = { ...item("c", 100, null), group: "Мой", pick: true };
    expect(resultLines(ru, test("choice", [...home, own], null, null))).toEqual([{ label: "Семья", text: "a", share: "≈\u00a019%" }]);
    expect(groupSummary(ru, "choice", home)).toEqual({ text: "a", share: "≈\u00a019%" });
    expect(groupSummary(ru, "choice", [own])).toEqual({ text: "Пока не выбрано", share: null });
  });

  it("names the exercise of a chosen group and counts everyone who can do as much", () => {
    const reps = { ...item("5–9", 6, "claimed"), group: "Подтягивания", pick: true, reach: 10 };
    expect(resultLines(ru, test("ladder", [reps], null, "5–9"))[1]).toEqual({
      label: "На словах", text: "Подтягивания: 5–9", share: "≈\u00a010%",
    });
    expect(groupSummary(ru, "ladder", [reps])).toEqual({ text: "5–9", share: "≈\u00a06%" });
    expect(groupSummary(ru, "ladder", [{ ...reps, status: "proven" }]).text).toBe("Проверено: 5–9");
  });

  it("counts a checklist only by answered items", () => {
    const t = test("checklist", [item("a", 50, "claimed"), item("b", 50, "no"), item("c", 50, null)], null, null);
    expect(resultLines(ru, t)[0].text).toBe("1 из 2 отвеченных");
  });
});

describe("byTest", () => {
  it("groups by test and keeps the server's order", () => {
    const skill = (test_id: string, item_id: string): ProfileSkill => ({
      item_id, test_id, test_title: test_id, group: "", category: "body", title: item_id, share: 5, source: null, status: "proven",
    });
    const groups = byTest([skill("body", "b1"), skill("body", "b2"), skill("it", "i1")]);
    expect(groups.map((g) => g.map((s) => s.item_id))).toEqual([["b1", "b2"], ["i1"]]);
  });
});
