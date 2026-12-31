import { useState } from "react";
import { DAY_MINUTES, fmtMinutes, isoDate, percent } from "../format";
import { useI18n } from "../i18n";
import RoleHistory from "./RoleHistory";
import RoleRing from "../RoleRing";
import { data, useSync } from "../store";
import type { Period } from "../types";
import { useAsync } from "../useAsync";
import { byCategories, byRoles, noRoleItems, restItem, type WheelItem } from "../wheel";

const PERIODS: Period[] = ["day", "week", "month", "year"];

type View = "roles" | "categories";
const VIEW_KEY = "whoami.wheelView";

export default function WheelPage({ userId, onOpenSheet }: { userId?: number; onOpenSheet: () => void }) {
  const { t } = useI18n();
  const fmtDate = (iso: string) =>
    new Date(`${iso}T00:00:00`).toLocaleDateString(t.locale, { day: "numeric", month: "short" });
  const [period, setPeriod] = useState<Period>("week");
  const [view, setViewState] = useState<View>(() =>
    localStorage.getItem(VIEW_KEY) === "categories" ? "categories" : "roles",
  );
  const setView = (v: View) => {
    localStorage.setItem(VIEW_KEY, v);
    setViewState(v);
  };
  const [date, setDate] = useState(isoDate(new Date()));
  const { rev } = useSync();
  const { data: w, error } = useAsync(
    () => data.wheel(period, date, userId),
    [period, date, userId, userId === undefined ? rev : 0],
  );

  // роль, историю которой открыли
  const [opened, setOpened] = useState<number | null>(null);
  if (opened !== null)
    return <RoleHistory roleId={opened} date={date} back={t.tabs.wheel} onBack={() => setOpened(null)} />;

  let items: WheelItem[] = [];
  if (w) items = view === "roles" ? [...byRoles(w.roles), ...noRoleItems(t, w)] : byCategories(t, w);
  const rest = w ? restItem(t, w) : null;
  if (rest) items.push(rest);

  return (
    <section className="stack">
      <div className="row between">
        <div className="seg">
          {PERIODS.map((p) => (
            <button key={p} className={p === period ? "active" : ""} onClick={() => setPeriod(p)}>
              {t.wheel.period[p]}
            </button>
          ))}
        </div>
        <input type="date" value={date} onChange={(e) => e.target.value && setDate(e.target.value)} />
      </div>

      <div className="row between">
        <div className="seg view-toggle" role="tablist" aria-label={t.wheel.view}>
          <button className={view === "roles" ? "active" : ""} onClick={() => setView("roles")}>
            {t.wheel.byRole}
          </button>
          <button className={view === "categories" ? "active" : ""} onClick={() => setView("categories")}>
            {t.wheel.byCategory}
          </button>
        </div>
        {userId === undefined && (
          <button className="link" onClick={onOpenSheet}>
            {t.sheet.open} →
          </button>
        )}
      </div>

      {error && <div className="error">{error}</div>}

      {w && (
        <div className="card wheel">
          <RoleRing items={items} full={w.counted_days * DAY_MINUTES} label={t.wheel.label}>
            <text x="160" y="160" textAnchor="middle" className="svg-big">
              {fmtMinutes(t, w.tracked_minutes)}
            </text>
            <text x="160" y="186" textAnchor="middle" className="svg-small">
              {w.start === w.end ? fmtDate(w.start) : `${fmtDate(w.start)} – ${fmtDate(w.end)}`}
            </text>
          </RoleRing>

          <ul className="list legend">
            {items.map((it) => (
              <li key={it.key} className={it.sleeping ? "muted" : ""}>
                <span className="dot" style={{ background: it.sleeping ? "transparent" : it.color, borderColor: it.color }} />
                {userId === undefined && it.roleId !== undefined ? (
                  <button className="grow open-role" onClick={() => setOpened(it.roleId!)}>
                    {it.name} <span className="go" aria-hidden="true">›</span>
                  </button>
                ) : (
                  <span className="grow">
                    {it.name}
                    {it.hint && <span className="hint">{it.hint}</span>}
                  </span>
                )}
                {it.sleeping ? (
                  <span className="small">{t.wheel.noTime}</span>
                ) : (
                  <>
                    <span>{fmtMinutes(t, it.minutes)}</span>
                    <span className="pct">{percent(it.share)}</span>
                  </>
                )}
              </li>
            ))}
          </ul>

          <div className="muted small stack-tight">
            {w.period !== "day" && <div>{t.wheel.countedDays(w.counted_days, w.days)}</div>}
            {w.outside_wheel_minutes > 0 && (
              <div>{t.wheel.outside(fmtMinutes(t, w.outside_wheel_minutes))}</div>
            )}
            {w.roles.length === 0 && <div>{t.wheel.noRoles}</div>}
          </div>
        </div>
      )}
    </section>
  );
}
