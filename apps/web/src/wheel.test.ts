import { describe, expect, it } from "vitest";
import { arcs, colorFor, PALETTE } from "./wheel";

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
