import { blockColor, useNow } from "../DayPlan";
import { fmtMinutes } from "../format";
import { useI18n, type Dict } from "../i18n";
import { periodBounds } from "../offline";
import { span, weekPlan, type Difference } from "../plan";
import { data } from "../store";
import type { PlanEvent, Role } from "../types";
import { useAsync } from "../useAsync";

interface Props {
  date: string;
  /** растёт, когда данные поменялись */
  changes: number;
  events: PlanEvent[];
  roles: Role[];
  color: (x: Pick<PlanEvent, "role_id" | "category">) => string;
  onOpenDay: (day: string) => void;
}

function describe(t: Dict, d: Difference): string {
  switch (d.kind) {
    case "skipped":
      return t.plan.wasNot(fmtMinutes(t, d.minutes));
    case "extra":
      return t.plan.extra(fmtMinutes(t, d.minutes));
    case "moved":
      return t.plan.moved(span(...d.fact), span(...d.plan));
    case "longer":
    case "shorter":
      return t.plan[d.kind](fmtMinutes(t, d.fact), fmtMinutes(t, d.plan));
    case "unanswered":
      return t.plan.unanswered;
  }
}

/** Сколько планировал и сколько вышло за неделю. Без оценок: только где план и факт разошлись. */
export default function WeekPlan({ date, changes, events, roles, color, onOpenDay }: Props) {
  const { t } = useI18n();
  const now = useNow();
  const [start, end] = periodBounds("week", date);
  const days = useAsync(() => data.days(start), [start, changes]);
  if (days.error) return <div className="error">{days.error}</div>;
  if (!days.data) return null;

  const { rows, differences } = weekPlan(days.data, events, start, end, now);
  const most = Math.max(1, ...rows.flatMap((r) => [r.planned, r.fact]));
  const name = (x: { role_id: number | null; category?: PlanEvent["category"] }) =>
    x.category ? t.category[x.category] : (roles.find((r) => r.id === x.role_id)?.name ?? t.plan.noRole);
  const total = (k: "planned" | "fact") => fmtMinutes(t, rows.reduce((s, r) => s + r[k], 0));
  const fmt = (iso: string, options: Intl.DateTimeFormatOptions) =>
    new Date(`${iso}T00:00:00`).toLocaleDateString(t.locale, options);
  const short = (iso: string) => fmt(iso, { day: "numeric", month: "short" });

  return (
    <>
      <div className="card plan-week">
        <p className="muted small">
          {short(start)} – {short(end)}
        </p>
        {rows.length === 0 ? (
          <p className="muted">{t.plan.noWeek}</p>
        ) : (
          <>
            <div className="plan-total">
              <div>
                <span className="muted small">{t.plan.planned}</span>
                <b>{total("planned")}</b>
              </div>
              <div>
                <span className="muted small">{t.plan.fact}</span>
                <b>{total("fact")}</b>
              </div>
            </div>
            <ul className="plan-rows">
              {rows.map((r) => {
                const c = r.key ? color({ role_id: r.role_id, category: r.category ?? null }) : "var(--muted)";
                return (
                  <li key={r.key} style={blockColor(c)}>
                    <div className="row">
                      <b>{name(r)}</b>
                      <span className="muted small">
                        {fmtMinutes(t, r.planned)} → {fmtMinutes(t, r.fact)}
                      </span>
                    </div>
                    <span className="bar planned" style={{ width: `${(r.planned / most) * 100}%` }} />
                    <span className="bar" style={{ width: `${(r.fact / most) * 100}%` }} />
                  </li>
                );
              })}
            </ul>
            <div className="plan-key muted small" aria-hidden="true">
              <span>
                <i className="bar planned" /> {t.plan.planned}
              </span>
              <span>
                <i className="bar" /> {t.plan.fact}
              </span>
            </div>
          </>
        )}
      </div>
      {rows.length > 0 && (
        <div className="card">
          <h3>{t.plan.differ}</h3>
          {differences.length === 0 && <p className="muted small">{t.plan.same}</p>}
          <ul className="list differences">
            {differences.map((d, i) => (
              <li key={i}>
                <button onClick={() => onOpenDay(d.day)}>
                  <span className="date muted small">
                    {short(d.day)}
                    <br />
                    {fmt(d.day, { weekday: "short" })}
                  </span>
                  <span className="grow">
                    <b>{d.title || name(d.target)}</b>
                    <br />
                    <span className="muted small">{describe(t, d)}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}
