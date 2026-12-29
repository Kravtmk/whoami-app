import { describe, expect, it } from "vitest";
import { RING, ringLabels, splits, textWidth } from "./ringLabels";
import type { WheelItem } from "./wheel";

const item = (key: string, name: string, minutes: number, emoji = "⭐"): WheelItem => ({
  key, name, minutes, share: minutes / 1000, color: "#fff", emoji, sleeping: false,
});
const kinds = (items: WheelItem[]) => ringLabels(items, 1000).map((l) => l.kind);

describe("splits", () => {
  it("cuts at spaces and inside CamelCase, as evenly as it can", () => {
    expect(splits("Время с Женой")[1]).toEqual(["Время", "с Женой"]);
    expect(splits("VideoContent")[1]).toEqual(["Video", "Content"]);
    expect(splits("Claude")).toEqual([["Claude"]]);
  });
});

describe("ringLabels", () => {
  const mine = [
    item("1", "Сон", 360), item("2", "Домашние Дела", 50), item("3", "Claude", 70),
    item("4", "VideoContent", 90), item("5", "Время с Женой", 90), item("6", "Спорт", 5),
    item("7", "Время С Детьми", 285), item("8", "Семья и близкие, без роли", 50),
  ];

  it("puts names where they fit and leaves the rest for the list", () => {
    expect(kinds(mine)).toEqual(["name", "short", "name", "name", "name", "mark", "name", "short"]);
  });

  it("keeps every line inside the ring and shorter than its arc", () => {
    for (const l of ringLabels(mine, 1000))
      for (const line of l.lines) {
        const r = Number(/A([\d.]+)/.exec(line.path)![1]);
        expect(r).toBeGreaterThan(RING.inner);
        expect(r).toBeLessThan(RING.outer);
        expect(textWidth(line.text, line.size)).toBeLessThan((l.item.minutes / 1000) * 2 * Math.PI * r);
      }
  });

  it("does not stack marks of tiny neighbours", () => {
    expect(kinds([item("1", "Сон", 980), item("2", "А", 5), item("3", "Б", 5), item("4", "В", 5)])
      .filter((k) => k === "mark")).toHaveLength(1);
  });

  it("skips empty roles and survives a single full circle", () => {
    expect(ringLabels([item("1", "Сон", 1000), item("2", "Нет", 0)], 1000).map((l) => l.kind)).toEqual(["name"]);
    expect(ringLabels([], 0)).toEqual([]);
  });

  it("writes only the percent when there is no emoji", () => {
    expect(ringLabels([item("rest", "Остальное", 500, "")], 1000)[0].lines.at(-1)!.text).toBe("50%");
  });
});
