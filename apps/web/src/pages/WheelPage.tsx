import { useState } from "react";
import { DAY_MINUTES, fmtMinutes, isoDate, percent } from "../format";
import { useI18n } from "../i18n";
import { data, useSync } from "../store";
import type { Period } from "../types";
import { useAsync } from "../useAsync";
import { arcs, byCategories, byRoles, noRoleItems, restItem, type WheelItem } from "../wheel";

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

  let items: WheelItem[] = [];
  if (w) items = view === "roles" ? [...byRoles(w.roles), ...noRoleItems(t, w)] : byCategories(t, w);
  const rest = w ? restItem(t, w) : null;
  if (rest) items.push(rest);
  const rings = arcs(
    items.map((it) => ({ key: it.key, value: it.minutes, color: it.color })),
    100, 100, 90, 58, (w?.counted_days ?? 0) * DAY_MINUTES,
  );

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
          <svg viewBox="0 0 200 200" role="img" aria-label={t.wheel.label}>
            <circle cx="100" cy="100" r="74" fill="none" stroke="var(--line)" strokeWidth="32" />
            {rings.map((a) => (
              <path key={a.key} d={a.path} style={{ fill: a.color }} className="arc" />
            ))}
            <text x="100" y="96" textAnchor="middle" className="svg-big">
              {fmtMinutes(t, w.tracked_minutes)}
            </text>
            <text x="100" y="116" textAnchor="middle" className="svg-small">
              {w.start === w.end ? fmtDate(w.start) : `${fmtDate(w.start)} – ${fmtDate(w.end)}`}
            </text>
          </svg>

          <ul className="list legend">
            {items.map((it) => (
              <li key={it.key} className={it.sleeping ? "muted" : ""}>
                <span className="dot" style={{ background: it.sleeping ? "transparent" : it.color, borderColor: it.color }} />
                <span className="grow">
                  {it.name}
                  {it.hint && <span className="hint">{it.hint}</span>}
                </span>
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
