import { describe, expect, it } from "vitest";
import { byTopic, cleanNote, recentTopics, roleEntries, splitNote, type Entry } from "./history";
import type { Segment } from "./types";

const seg = (id: number, role_id: number | null, minutes: number, note: string | null = null): Segment => ({
  id, role_id, minutes, note, role_name: null, source: "web",
});
const days = {
  "2026-12-30": { segments: [seg(5, 1, 60, "Terraform, модули"), seg(6, 1, 30)], highlights: [] },
  "2026-12-21": { segments: [seg(3, 1, 90, "kubernetes"), seg(4, 2, 60, "Грудь")], highlights: [] },
  "2026-12-22": { segments: [seg(7, 1, 60, "terraform, state"), seg(8, null, 60, "Terraform")], highlights: [] },
  "2026-11-01": { segments: [seg(1, 1, 60, "Linux")], highlights: [] },
};

describe("history of a role", () => {
  const list = roleEntries(days, 1, "2026-12-01");

  it("takes only this role, newest first", () => {
    expect(list.map((e) => e.id)).toEqual([6, 5, 7, 3]);
  });

  it("adds up time by topic, whatever the case, without a note last", () => {
    expect(byTopic(list)).toEqual([
      { name: "Terraform", minutes: 120 }, { name: "kubernetes", minutes: 90 }, { name: "", minutes: 30 },
    ]);
  });

  it("suggests recent topics once each", () => {
    expect(recentTopics(list)).toEqual(["Terraform", "kubernetes"]);
    expect(recentTopics(list, 1)).toEqual(["Terraform"]);
    expect(recentTopics([] as Entry[])).toEqual([]);
  });
});

describe("notes", () => {
  it("the topic ends at the first comma", () => {
    expect(splitNote("Грудь, 130 отжиманий, 5 подходов")).toEqual({ topic: "Грудь", detail: "130 отжиманий, 5 подходов" });
    expect(splitNote("Бег")).toEqual({ topic: "Бег", detail: "" });
    expect(splitNote(" , 5 км\nпо парку")).toEqual({ topic: "", detail: "5 км\nпо парку" });
    expect(splitNote("a\nb")).toEqual({ topic: "a\nb", detail: "" });
    expect(splitNote(null)).toEqual({ topic: "", detail: "" });
  });

  it("drops the comma of a topic without details", () => {
    expect(cleanNote("Terraform, ")).toBe("Terraform");
    expect(cleanNote(" , ")).toBe("");
  });
});
