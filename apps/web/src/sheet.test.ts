import { describe, expect, it } from "vitest";
import { DICTS } from "./i18n";
import { idealRows, idealTotal, roleColors, weeks } from "./sheet";
import type { Role, Wheel, WheelRole } from "./types";

const role = (id: number, ideal: number | null, status: Role["status"] = "on"): Role => ({
  id, name: `r${id}`, category: "other", status, color: null, sort: 0, ideal,
});
const fact = (role_id: number, minutes: number): WheelRole => ({
  role_id, name: `r${role_id}`, category: "other", color: null, minutes, share: minutes / 1440,
  share_of_tracked: 0, share_of_period: 0, sleeping: minutes === 0,
});
const wheel = (roles: WheelRole[], rest: number) =>
  ({ roles, rest_minutes: rest, rest_share: rest / 1440, counted_days: 1 }) as Wheel;

describe("weeks", () => {
  it("covers 12 full weeks, also over the clock change", () => {
    const day = { day: "2026-10-25", time: [{ role_id: 1, category: null, minutes: 60 }], highlights: ["x"] };
    const w = weeks({ start: "2026-10-05", end: "2026-12-27", days: [day] }, "2026-12-23");
    expect(w.map((x) => x.days.length)).toEqual(Array(12).fill(7));
    expect(w[1].start).toBe("2026-10-12");
    expect(w[2].days[6]).toEqual({ ...day, future: false });
    expect(w[11].days.map((d) => d.future)).toEqual([false, false, false, true, true, true, true]);
    expect(new Set(w.flatMap((x) => x.days.map((d) => d.day))).size).toBe(84);
  });
});

describe("ideal", () => {
  it("leaves the rest up to 100% and ignores roles that are not in the wheel", () => {
    const roles = [role(1, 33), role(2, 50, "off"), role(3, null)];
    expect(idealTotal(roles)).toBe(33);
    const rows = idealRows(DICTS.ru, { roles, wheel: wheel([fact(1, 480), fact(3, 0)], 960) });
    expect(rows.map((r) => [r.key, r.ideal])).toEqual([["r1", 0.33], ["r3", null], ["rest", 0.67]]);
    // цвет третьей роли не съезжает из-за выключенной второй
    expect(rows[1].color).toBe(roleColors(roles).get(3));
    expect(rows[1].color).toBe("var(--c3)");
  });

  it("shows time without a role before the rest, with no ideal", () => {
    const w = { ...wheel([fact(1, 480)], 720), no_role: [{ category: "life" as const, minutes: 240, share: 240 / 1440 }] };
    const rows = idealRows(DICTS.ru, { roles: [role(1, 33)], wheel: w });
    expect(rows.map((r) => [r.name, r.ideal])).toEqual([["r1", 0.33], ["Семья и близкие, без роли", null], ["Остальное", 0.67]]);
  });

  it("has no ideal for the rest until a person sets one", () => {
    const rows = idealRows(DICTS.ru, { roles: [role(1, null)], wheel: wheel([fact(1, 480)], 960) });
    expect(rows.map((r) => r.ideal)).toEqual([null, null]);
  });
});
