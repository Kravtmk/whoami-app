import { describe, expect, it } from "vitest";
import type { WheelRole } from "./types";
import { arcs, byCategories, colorFor, PALETTE } from "./wheel";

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
  share_of_tracked: 0,
  share_of_period: 0,
  sleeping: minutes === 0,
});

describe("byCategories", () => {
  it("sums minutes per category in fixed order and skips empty categories", () => {
    const out = byCategories([role(1, "body", 420), role(2, "work", 120), role(3, "work", 60), role(4, "growth", 0)]);
    expect(out.map((c) => c.name)).toEqual(["Работа", "Развитие", "Тело"]);
    expect(out[0].minutes).toBe(180);
    expect(out[0].share).toBeCloseTo(0.3);
    expect(out[0].hint).toBe("r2, r3");
    expect(out[1].sleeping).toBe(true);
    expect(out[2].share).toBeCloseTo(0.7);
  });

  it("handles no time at all", () => {
    const out = byCategories([role(1, "life", 0)]);
    expect(out[0]).toMatchObject({ name: "Семья и близкие", share: 0, sleeping: true });
  });
});
