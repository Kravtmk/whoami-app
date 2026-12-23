import { describe, expect, it } from "vitest";
import { haze } from "./Figure";

describe("haze", () => {
  it("thins out as clarity grows, but never hides or fully bares the figure", () => {
    expect(haze(0)).toBeGreaterThan(haze(0.5));
    expect(haze(0.5)).toBeGreaterThan(haze(1));
    expect(haze(1)).toBeGreaterThan(0);
    expect(haze(-1)).toBe(haze(0));
    expect(haze(2)).toBe(haze(1));
  });
});
