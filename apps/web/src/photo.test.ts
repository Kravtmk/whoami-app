import { describe, expect, it } from "vitest";
import { crop, fit } from "./photo";

describe("fit", () => {
  it("keeps proportions and never enlarges", () => {
    expect(fit(4000, 3000)).toEqual([1600, 1200]);
    expect(fit(3000, 4000)).toEqual([1200, 1600]);
    expect(fit(640, 480)).toEqual([640, 480]);
    expect(fit(10000, 1)).toEqual([1600, 1]);
  });
});

describe("crop", () => {
  it("takes a square around the point and stays inside the picture", () => {
    expect(crop(1000, 2000, 1, 500, 800)).toEqual({ left: 0, top: 300, side: 1000 });
    expect(crop(1000, 2000, 2, 500, 800)).toEqual({ left: 250, top: 550, side: 500 });
    expect(crop(1000, 2000, 2, -50, 9999)).toEqual({ left: 0, top: 1500, side: 500 });
  });
});
