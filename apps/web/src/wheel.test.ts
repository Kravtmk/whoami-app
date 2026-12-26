import { describe, expect, it } from "vitest";
import { DICTS } from "./i18n";
import type { Wheel, WheelRole } from "./types";
import { arcs, byCategories, colorFor, noRoleItems, PALETTE, restItem } from "./wheel";

const { ru } = DICTS;

describe("arcs", () => {
  it("skips zero slices and keeps order", () => {
    const out = arcs(
      [
        { key: 1, value: 30, color: "#000" },
        { key: 2, value: 0, color: "#111" },
        { key: 3, value: 10, color: "#222" },
      ],
      50, 50, 40, 25,
    );
    expect(out.map((a) => a.key)).toEqual([1, 3]);
    expect(out[0].path.startsWith("M50.000 10.000")).toBe(true);
    // первая дуга 270° — большая
    expect(out[0].path).toContain(" 0 1 1 ");
  });

  it("returns nothing for empty data", () => {
    expect(arcs([], 50, 50, 40, 25)).toEqual([]);
  });

  it("single slice draws almost full ring", () => {
    const [a] = arcs([{ key: 1, value: 5, color: "#000" }], 50, 50, 40, 25);
    expect(a.path).toContain(" 0 1 1 ");
  });
});

describe("arcs with full circle", () => {
  it("leaves a gap when slices do not fill the day", () => {
    const [a] = arcs([{ key: 1, value: 360, color: "#000" }], 50, 50, 40, 25, 1440);
    expect(a.path).toContain("A40 40 0 0 1 90.000 50.000"); // четверть круга
  });
});

describe("restItem", () => {
  it("is computed from the day and hidden when the day is full", () => {
    const w = { rest_minutes: 240, rest_share: 0.1667 } as Wheel;
    expect(restItem(ru, w)).toMatchObject({ name: "Остальное", minutes: 240, share: 0.1667 });
    expect(restItem(ru, { ...w, rest_minutes: 0 })).toBeNull();
  });
});

describe("colorFor", () => {
  it("uses role color or palette", () => {
    expect(colorFor("#123456", 0)).toBe("#123456");
    expect(colorFor(null, PALETTE.length + 1)).toBe(PALETTE[1]);
  });
});

const role = (id: number, category: WheelRole["category"], minutes: number): WheelRole => ({
  role_id: id,
  name: `r${id}`,
  category,
  color: null,
  minutes,
  share: minutes / 1440,
  share_of_tracked: 0,
  share_of_period: 0,
  sleeping: minutes === 0,
});

describe("byCategories", () => {
  it("sums minutes per category in fixed order and skips empty categories", () => {
    const out = byCategories(ru, { roles: [role(1, "body", 420), role(2, "work", 120), role(3, "work", 60), role(4, "growth", 0)] });
    expect(out.map((c) => c.name)).toEqual(["Работа", "Развитие", "Тело"]);
    expect(out[0].minutes).toBe(180);
    expect(out[0].share).toBeCloseTo(180 / 1440);
    expect(out[0].hint).toBe("r2, r3");
    expect(out[1].sleeping).toBe(true);
    expect(out[2].share).toBeCloseTo(420 / 1440);
  });

  it("shows leisure between body and home", () => {
    // сон 8 ч, игры 5 ч, тренировка 1 ч, школа 6 ч
    const out = byCategories(ru, { roles: [
      role(1, "home", 0), role(2, "body", 480), role(3, "leisure", 300), role(4, "body", 60), role(5, "growth", 360),
    ] });
    expect(out.map((c) => c.name)).toEqual(["Развитие", "Тело", "Досуг", "Дом"]);
    expect(out[2]).toMatchObject({ minutes: 300, share: 300 / 1440 });
  });

  it("keeps sleep apart from body", () => {
    const sleep = { ...role(1, "sleep", 480), name: "Сон" };
    const out = byCategories(ru, { roles: [sleep, role(2, "body", 60)] });
    expect(out.map((c) => [c.name, c.minutes, c.hint])).toEqual([["Тело", 60, "r2"], ["Сон", 480, undefined]]);
  });

  it("handles no time at all", () => {
    const out = byCategories(ru, { roles: [role(1, "life", 0)] });
    expect(out[0]).toMatchObject({ name: "Семья и близкие", share: 0, sleeping: true });
  });
});

describe("time without a role", () => {
  const no_role = [
    { category: "body" as const, minutes: 60, share: 60 / 1440 },
    { category: "life" as const, minutes: 240, share: 240 / 1440 },
  ];

  it("is a slice of its own next to roles", () => {
    expect(noRoleItems(ru, { no_role }).map((i) => [i.name, i.minutes])).toEqual([
      ["Семья и близкие, без роли", 240], ["Тело, без роли", 60],
    ]);
    expect(noRoleItems(ru, {})).toEqual([]); // ответ, сохранённый прежней версией
  });

  it("adds up with roles of the same category", () => {
    const out = byCategories(ru, { roles: [role(1, "life", 120), role(2, "work", 0)], no_role });
    expect(out.map((c) => [c.name, c.minutes, c.hint, c.sleeping])).toEqual([
      ["Работа", 0, "r2", true],
      ["Семья и близкие", 360, "r1 · без роли", false],
      ["Тело", 60, "без роли", false],
    ]);
    expect(out[1].share).toBeCloseTo(360 / 1440);
  });
});
