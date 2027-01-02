import { describe, expect, it } from "vitest";
import { applyOps, dropUnsent, type Op, type Snapshot } from "./offline";
import { clock, hoursShown, inputTime, parseSpan, toAsk, weekPlan, withLanes } from "./plan";
import type { PlanEvent, Segment } from "./types";

const ev = (id: number, day: string, start: number, end: number, extra: Partial<PlanEvent> = {}): PlanEvent => ({
  id, day, title: `e${id}`, start_min: start, end_min: end, role_id: 1, category: null, skipped: false, segment_id: null, ...extra,
});
const seg = (id: number, role_id: number, minutes: number, extra: Partial<Segment> = {}): Segment => ({
  id, role_id, minutes, role_name: "?", note: null, source: "web", ...extra,
});
const now = { day: "2027-01-02", minute: 1000 };

describe("time", () => {
  it("shows and reads the end of the day", () => {
    expect([clock(0), clock(510), clock(1440), inputTime(1440)]).toEqual(["00:00", "08:30", "24:00", "00:00"]);
    expect(parseSpan("08:30", "10:00")).toEqual({ start: 510, minutes: 90 });
    expect(parseSpan("23:00", "00:00")).toEqual({ start: 1380, minutes: 60 });
    expect(parseSpan("10:00", "10:00")).toBeNull();
    expect(parseSpan("10:00", "09:00")).toBeNull();
    expect(parseSpan("", "09:00")).toBeNull();
    expect(parseSpan("09:00", "")).toBeNull();
  });
});

describe("day", () => {
  it("asks only about what is over and has no answer", () => {
    const events = [
      ev(1, "2027-01-02", 900, 1000), ev(2, "2027-01-02", 900, 1001), ev(3, "2027-01-02", 1, 2, { skipped: true }),
      ev(4, "2027-01-02", 1, 2, { segment_id: 9 }), ev(5, "2027-01-03", 1, 2),
    ];
    expect(toAsk(events, now).map((e) => e.id)).toEqual([1]);
  });

  it("puts overlapping events side by side", () => {
    const x = (start: number, end: number) => ({ start, end });
    const lanes = withLanes([x(600, 660), x(540, 620), x(620, 700), x(700, 720)]);
    expect(lanes.map((l) => [l.start, l.lane, l.lanes])).toEqual([[540, 0, 2], [600, 1, 2], [620, 0, 2], [700, 0, 1]]);
  });

  it("shows more hours only when needed", () => {
    expect(hoursShown([])).toEqual([7, 22]);
    expect(hoursShown([{ start: 350, end: 1430 }])).toEqual([5, 24]);
  });
});

describe("week", () => {
  const days = {
    "2026-12-27": { segments: [seg(1, 1, 500)], highlights: [] }, // прошлая неделя
    "2026-12-30": { segments: [seg(2, 1, 60, { start_min: 630 }), seg(3, 2, 480)], highlights: [] },
    "2027-01-01": { segments: [seg(4, 1, 45, { start_min: 600 }), seg(5, 1, 30, { note: "extra" })], highlights: [] },
  };
  const events = [
    ev(1, "2026-12-30", 600, 660, { segment_id: 2 }),
    ev(2, "2027-01-01", 600, 660, { segment_id: 4 }),
    ev(3, "2027-01-01", 700, 760, { skipped: true }),
    ev(4, "2027-01-02", 900, 960, { role_id: null }),
    ev(5, "2027-01-03", 900, 960),
    ev(6, "2027-01-04", 900, 960),
  ];
  const week = weekPlan(days, events, "2026-12-28", "2027-01-03", now);

  it("compares plan and fact by role, without roles that had no plan", () => {
    expect(week.rows).toEqual([
      { key: "r1", role_id: 1, category: null, planned: 240, fact: 135 },
      { key: "", role_id: null, category: null, planned: 60, fact: 0 },
    ]);
  });

  it("lists every difference, newest day first", () => {
    expect(week.differences.map((d) => [d.day, d.kind, d.title])).toEqual([
      ["2027-01-02", "unanswered", "e4"],
      ["2027-01-01", "shorter", "e2"],
      ["2027-01-01", "skipped", "e3"],
      ["2027-01-01", "extra", "extra"],
      ["2026-12-30", "moved", "e1"],
    ]);
  });
});

describe("answers without the server", () => {
  const day = "2027-01-02";
  const base: Snapshot = {
    since: "2026-01-01",
    roles: [],
    days: { [day]: { segments: [seg(7, 1, 60, { start_min: 600 })], highlights: [] } },
    calendar: {
      connected: true, stale: false, fetched_at: null, problem: null, topics: [],
      events: [ev(1, day, 600, 660, { segment_id: 7 }), ev(2, day, 700, 760, { role_id: null })],
    },
  };
  const done: Op = {
    id: "a", kind: "event.done", tempId: -5, day, eventId: 2, title: "e2", start: 710, minutes: 30, category: "life",
  };
  const view = (ops: Op[]) => {
    const v = applyOps(base, ops);
    return [
      v.days[day].segments.map((s) => [s.id, s.start_min, s.minutes]),
      v.calendar!.events.map((e) => [e.segment_id, e.skipped]),
    ];
  };

  it("turns an event into time once", () => {
    const first = [[[7, 600, 60], [-5, 710, 30]], [[7, false], [-5, false]]];
    expect(view([done])).toEqual(first);
    const again = { ...done, id: "b", tempId: -6, minutes: 40 } as Op;
    expect(view([done, again])).toEqual([[[7, 600, 60], [-6, 710, 40]], [[7, false], [-6, false]]]);
    expect(dropUnsent([done], -5)).toEqual([]);
  });

  it("skips, takes back and follows a deleted entry", () => {
    const skip: Op = { id: "s", kind: "event.skip", day, eventId: 1 };
    expect(view([skip])).toEqual([[], [[null, true], [null, false]]]);
    expect(view([skip, { ...skip, id: "r", kind: "event.reset" }])).toEqual([[], [[null, false], [null, false]]]);
    expect(view([{ id: "d", kind: "segment.delete", day, segmentId: 7 }])[1]).toEqual([[null, false], [null, false]]);
  });
});
