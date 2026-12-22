import { describe, expect, it } from "vitest";
import { fmtMinutes, parseMinutes, percent } from "./format";
import { DICTS } from "./i18n";

describe("parseMinutes", () => {
  it.each([
    ["90", 90],
    ["1:30", 90],
    ["1ч30", 90],
    ["1ч 30м", 90],
    ["2h", 120],
    ["1.5ч", 90],
    ["1,5 ч", 90],
    ["45 мин", 45],
    ["1 час 30 минут", 90],
    ["1 hour 30 minutes", 90],
    ["2 ore", 120],
    ["1 ora 15", 75],
    ["45 minuti", 45],
  ])("%s → %i", (raw, want) => expect(parseMinutes(raw)).toBe(want));

  it.each(["", "abc", "0", "1441", "25:00"])("%s → null", (raw) =>
    expect(parseMinutes(raw)).toBeNull(),
  );
});

describe("fmtMinutes", () => {
  it("formats", () => {
    expect(fmtMinutes(DICTS.ru, 45)).toBe("45 мин");
    expect(fmtMinutes(DICTS.ru, 60)).toBe("1 ч");
    expect(fmtMinutes(DICTS.ru, 90)).toBe("1 ч 30 мин");
    expect(fmtMinutes(DICTS.en, 90)).toBe("1 h 30 min");
  });
});

describe("percent", () => {
  it("rounds and marks tiny shares", () => {
    expect(percent(0.333)).toBe("33%");
    expect(percent(0.004)).toBe("<1%");
    expect(percent(0)).toBe("0%");
  });
});
