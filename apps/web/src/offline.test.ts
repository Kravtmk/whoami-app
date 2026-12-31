import { describe, expect, it } from "vitest";
import { applyOps, dayView, dropUnsent, noteUnsent, periodBounds, replaceId, wheelView, type Op, type Snapshot } from "./offline";
import type { Role, Segment } from "./types";

const role = (id: number, name: string, extra: Partial<Role> = {}): Role => ({
  id, name, category: "other", status: "on", color: null, sort: 0, ideal: null, ...extra,
});
const seg = (id: number, role_id: number, minutes: number): Segment => ({
  id, role_id, minutes, role_name: "?", note: null, source: "web",
});
const base: Snapshot = {
  since: "2025-01-01",
  roles: [role(1, "Sleep"), role(2, "Dad"), role(3, "Gamer", { status: "paused" })],
  days: {
    "2026-12-21": { segments: [seg(10, 1, 480), seg(11, 2, 120)], highlights: [{ id: 5, text: "a", role_id: null }] },
    "2026-12-22": { segments: [seg(12, 3, 60)], highlights: [] },
  },
};

describe("applyOps", () => {
  it("shows a role and time that the server has not seen", () => {
    const ops: Op[] = [
      { id: "a", kind: "role.add", tempId: -5, name: "Runner", category: "body" },
      { id: "b", kind: "segment.add", tempId: -6, day: "2026-12-25", roleId: -5, roleName: "Runner", minutes: 30 },
      { id: "c", kind: "highlight.add", tempId: -7, day: "2026-12-25", text: "5 km" },
      { id: "d", kind: "role.patch", roleId: -5, change: { status: "paused" } },
    ];
    const view = applyOps(base, ops);
    expect(view.roles.map((r) => [r.name, r.status])).toEqual([
      ["Sleep", "on"], ["Dad", "on"], ["Gamer", "paused"], ["Runner", "paused"],
    ]);
    const day = dayView(1, "2026-12-25", view);
    expect(day.tracked_minutes).toBe(30);
    expect(day.segments[0].role_name).toBe("Runner");
    expect(day.highlights[0].text).toBe("5 km");
    expect(base.roles).toHaveLength(3); // копия сервера не тронута
    expect(base.days["2026-12-25"]).toBeUndefined();
  });

  it("removes entries and roles", () => {
    const view = applyOps(base, [
      { id: "a", kind: "segment.delete", day: "2026-12-21", segmentId: 10 },
      { id: "b", kind: "highlight.delete", day: "2026-12-21", highlightId: 5 },
      { id: "c", kind: "role.delete", roleId: 1 },
    ]);
    expect(dayView(1, "2026-12-21", view)).toMatchObject({ tracked_minutes: 120, highlights: [] });
    expect(view.roles.map((r) => r.id)).toEqual([2, 3]);
  });
});

describe("queue", () => {
  const add: Op = { id: "a", kind: "segment.add", tempId: -6, day: "2026-12-25", roleId: 2, roleName: "Dad", minutes: 30 };

  it("drops an unsent entry, but not one the server may have received", () => {
    expect(dropUnsent([add], -6)).toEqual([]);
    expect(dropUnsent([{ ...add, sent: true }], -6)).toBeNull();
    expect(dropUnsent([], -6)).toBeNull();
  });

  it("puts the real id everywhere the temporary one was used", () => {
    const ops: Op[] = [
      { ...add, roleId: -5 },
      { id: "b", kind: "role.patch", roleId: -5, change: { ideal: 10 } },
      { id: "c", kind: "segment.delete", day: "2026-12-25", segmentId: -9 },
    ];
    const next = replaceId(ops, -5, 77);
    expect(next.map((o) => ("roleId" in o ? o.roleId : null))).toEqual([77, 77, null]);
    expect(replaceId(ops, -9, 78)[2]).toMatchObject({ segmentId: 78 });
  });
});

describe("time without a role", () => {
  const day = "2026-12-25";
  const friends: Op = { id: "a", kind: "segment.add", tempId: -6, day, category: "life", note: "у друзей", minutes: 240 };
  const view = applyOps(base, [friends, { id: "b", kind: "segment.add", tempId: -7, day, roleId: 2, roleName: "Dad", minutes: 60 }]);

  it("is shown before the server has seen it", () => {
    const d = dayView(1, day, view);
    expect(d.tracked_minutes).toBe(300);
    expect(d.segments[0]).toMatchObject({ role_id: null, role_name: null, category: "life", note: "у друзей" });
    expect(d.segments[1].role_name).toBe("Dad");
  });

  it("is counted in the wheel apart from roles and from paused time", () => {
    const w = wheelView(1, "week", day, view)!;
    expect(w.no_role).toEqual([{ category: "life", minutes: 240, share: 0.0556 }]);
    expect(w).toMatchObject({ counted_days: 3, tracked_minutes: 960, outside_wheel_minutes: 60 });
    expect(w.roles.find((r) => r.name === "Dad")?.minutes).toBe(180);
  });

  it("is not touched when a role gets its real id", () => {
    expect(replaceId([friends], -5, 77)).toEqual([friends]);
    expect(replaceId([{ id: "c", kind: "segment.delete", day, segmentId: -6 }], -6, 9)[0]).toMatchObject({ segmentId: 9 });
  });
});

describe("wheel", () => {
  it("knows the bounds of a period", () => {
    expect(periodBounds("week", "2026-12-27")).toEqual(["2026-12-21", "2026-12-27"]);
    expect(periodBounds("week", "2026-12-21")).toEqual(["2026-12-21", "2026-12-27"]);
    expect(periodBounds("month", "2028-02-10")).toEqual(["2028-02-01", "2028-02-29"]);
    expect(periodBounds("month", "2026-12-25")).toEqual(["2026-12-01", "2026-12-31"]);
    expect(periodBounds("year", "2026-12-25")).toEqual(["2026-01-01", "2026-12-31"]);
  });

  it("counts like the server", () => {
    const w = wheelView(1, "week", "2026-12-25", base)!;
    expect(w).toMatchObject({
      days: 7, counted_days: 2, tracked_minutes: 660, rest_minutes: 2220, outside_wheel_minutes: 60,
    });
    expect(w.roles.map((r) => [r.role_id, r.minutes, r.share])).toEqual([[1, 480, 0.1667], [2, 120, 0.0417]]);
    expect(wheelView(1, "day", "2026-12-25", base)).toMatchObject({ counted_days: 1, rest_share: 1 });
  });

  it("does not guess about days older than the copy", () => {
    expect(wheelView(1, "year", "2024-05-01", base)).toBeNull();
  });
});

describe("a note on an entry", () => {
  const day = "2026-12-21";
  const add: Op = { id: "a", kind: "segment.add", tempId: -6, day, roleId: 2, roleName: "Dad", minutes: 30, note: "Lego" };

  it("is shown before the server has seen it", () => {
    const view = applyOps(base, [
      add,
      { id: "b", kind: "segment.note", day, segmentId: 11, note: "Zoo" },
      { id: "c", kind: "segment.note", day, segmentId: -6, note: "" },
    ]);
    expect(view.days[day].segments.map((s) => s.note)).toEqual([null, "Zoo", null]);
  });

  it("goes into the entry itself while that is unsent", () => {
    expect(noteUnsent([add], -6, "Chess")).toEqual([{ ...add, note: "Chess" }]);
    expect(noteUnsent([{ ...add, sent: true }], -6, "Chess")).toBeNull();
    expect(replaceId([{ id: "b", kind: "segment.note", day, segmentId: -6, note: "x" }], -6, 9)[0]).toMatchObject({ segmentId: 9 });
  });

  it("knows the last 12 weeks like the server", () => {
    expect(periodBounds("12weeks", "2026-12-30")).toEqual(["2026-10-12", "2027-01-03"]);
  });
});
