import { useState } from "react";
import { api } from "../api";
import { fmtMinutes, isoDate, percent } from "../format";
import type { Period } from "../types";
import { useAsync } from "../useAsync";
import { arcs, byCategories, byRoles } from "../wheel";

const PERIODS: { id: Period; label: string }[] = [
  { id: "day", label: "День" },
  { id: "week", label: "Неделя" },
  { id: "month", label: "Месяц" },
  { id: "year", label: "Год" },
];

const fmtDate = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString("ru-RU", { day: "numeric", month: "short" });

type View = "roles" | "categories";
const VIEW_KEY = "whoami.wheelView";

export default function WheelPage({ userId }: { userId?: number }) {
  const [period, setPeriod] = useState<Period>("week");
  const [view, setViewState] = useState<View>(() =>
    localStorage.getItem(VIEW_KEY) === "categories" ? "categories" : "roles",
  );
  const setView = (v: View) => {
    localStorage.setItem(VIEW_KEY, v);
    setViewState(v);
  };
  const [date, setDate] = useState(isoDate(new Date()));
  const { data: w, error } = useAsync(() => api.wheel(period, date, userId), [period, date, userId]);

  const items = view === "roles" ? byRoles(w?.roles ?? []) : byCategories(w?.roles ?? []);
  const rings = arcs(
    items.map((it) => ({ key: it.key, value: it.minutes, color: it.color })),
    100, 100, 90, 58,
  );

  return (
    <section className="stack">
      <div className="row between">
        <div className="seg">
          {PERIODS.map((p) => (
            <button key={p.id} className={p.id === period ? "active" : ""} onClick={() => setPeriod(p.id)}>
              {p.label}
            </button>
          ))}
        </div>
        <input type="date" value={date} onChange={(e) => e.target.value && setDate(e.target.value)} />
      </div>

      <div className="seg view-toggle" role="tablist" aria-label="Как считать колесо">
        <button className={view === "roles" ? "active" : ""} onClick={() => setView("roles")}>
          По ролям
        </button>
        <button className={view === "categories" ? "active" : ""} onClick={() => setView("categories")}>
          По категориям
        </button>
      </div>

      {error && <div className="error">{error}</div>}

      {w && (
        <div className="card wheel">
          <svg viewBox="0 0 200 200" role="img" aria-label="Колесо ролей">
            <circle cx="100" cy="100" r="74" fill="none" stroke="var(--line)" strokeWidth="32" />
            {rings.map((a) => (
              <path key={a.key} d={a.path} style={{ fill: a.color }} className="arc" />
            ))}
            <text x="100" y="96" textAnchor="middle" className="svg-big">
              {fmtMinutes(w.tracked_minutes)}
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
                  <span className="small">нет времени</span>
                ) : (
                  <>
                    <span>{fmtMinutes(it.minutes)}</span>
                    <span className="pct">{percent(it.share)}</span>
                  </>
                )}
              </li>
            ))}
          </ul>

          <div className="muted small stack-tight">
            <div>Не внесено: {fmtMinutes(w.unaccounted_minutes)} из {fmtMinutes(w.period_minutes)}</div>
            {w.outside_wheel_minutes > 0 && (
              <div>На ролях на паузе или выключенных: {fmtMinutes(w.outside_wheel_minutes)}</div>
            )}
            {items.length === 0 && <div>Нет включённых ролей.</div>}
          </div>
        </div>
      )}
    </section>
  );
}
