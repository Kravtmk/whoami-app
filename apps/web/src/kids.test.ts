import { describe, expect, it } from "vitest";
import { byThing, minutesOf, targetOf, THINGS, timeInWords } from "./kids";
import type { Role, Segment } from "./types";

const role = (id: number, category: Role["category"], status: Role["status"] = "on"): Role => ({
  id, category, status, name: `r${id}`, color: null, sort: 0, ideal: null,
});
const segment = (id: number, minutes: number, what: Partial<Segment>): Segment => ({
  id, minutes, role_id: null, role_name: null, note: null, source: "web", ...what,
});
const sleep = THINGS[0];
const games = THINGS[2];

describe("kids", () => {
  it("adds up roles and categories under one picture, the rest is kept as other", () => {
    const got = byThing(
      [segment(1, 60, { category: "leisure" }), segment(2, 15, { role_id: 7 }), segment(3, 30, { category: "work" })],
      [role(7, "leisure")],
    );
    expect(minutesOf(got.get("games"))).toBe(75);
    expect(minutesOf(got.get("other"))).toBe(30);
    expect(minutesOf(got.get("sport"))).toBe(0);
  });

  it("writes sleep on its role and other things on a category", () => {
    expect(targetOf(sleep, [role(1, "sleep")], "Сон")).toEqual({ roleId: 1 });
    expect(targetOf(sleep, [role(1, "sleep", "off")], "Сон")).toEqual({ category: "sleep", note: "Сон" });
    expect(targetOf(games, [role(2, "leisure")], "Игры")).toEqual({ category: "leisure", note: "Игры" });
  });

  it("names time in words", () => {
    expect(timeInWords("ru-RU", 540)).toBe("9 часов");
    expect(timeInWords("ru-RU", 195)).toBe("3 часа 15 минут");
    expect(timeInWords("en-GB", 60)).toBe("1 hour");
  });
});
