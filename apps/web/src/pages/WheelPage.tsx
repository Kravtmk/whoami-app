import { useState } from "react";
import { api } from "../api";
import { fmtMinutes, isoDate, percent } from "../format";
import type { Period } from "../types";
import { useAsync } from "../useAsync";
import { arcs, colorFor } from "../wheel";

const PERIODS: { id: Period; label: string }[] = [
  { id: "day", label: "День" },
  { id: "week", label: "Неделя" },
  { id: "month", label: "Месяц" },
  { id: "year", label: "Год" },
];

const fmtDate = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString("ru-RU", { day: "numeric", month: "short" });

export default function WheelPage({ userId }: { userId?: number }) {
  const [period, setPeriod] = useState<Period>("week");
  const [date, setDate] = useState(isoDate(new Date()));
  const { data: w, error } = useAsync(() => api.wheel(period, date, userId), [period, date, userId]);

  const colored = (w?.roles ?? []).map((r, i) => ({ ...r, c: colorFor(r.color, i) }));
  const rings = arcs(
    colored.map((r) => ({ key: r.role_id, value: r.minutes, color: r.c })),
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
            {colored.map((r) => (
              <li key={r.role_id} className={r.sleeping ? "muted" : ""}>
                <span className="dot" style={{ background: r.sleeping ? "transparent" : r.c, borderColor: r.c }} />
                <span className="grow">{r.name}</span>
                {r.sleeping ? (
                  <span className="small">нет времени</span>
                ) : (
                  <>
                    <span>{fmtMinutes(r.minutes)}</span>
                    <span className="pct">{percent(r.share_of_tracked)}</span>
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
            {colored.length === 0 && <div>Нет включённых ролей.</div>}
          </div>
        </div>
      )}
    </section>
  );
}
