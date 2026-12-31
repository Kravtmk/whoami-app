import { useEffect, useState } from "react";
import { roleEmojis } from "../emoji";
import { fmtMinutes } from "../format";
import { byTopic, splitNote } from "../history";
import { useI18n } from "../i18n";
import { periodBounds } from "../offline";
import { data, useSync } from "../store";
import { useAsync } from "../useAsync";
import { colorFor } from "../wheel";

const PERIODS = ["week", "month", "12weeks"] as const;
/** сколько записей показать сразу */
const SHORT = 7;

interface Props {
  roleId: number;
  /** период — тот, в который попадает этот день */
  date: string;
  /** подпись на кнопке «назад» */
  back: string;
  onBack: () => void;
}

/** Что именно делал в роли: сумма за период, время по темам и записи по дням. Только свои. */
export default function RoleHistory({ roleId, date, back, onBack }: Props) {
  const { t } = useI18n();
  const { rev } = useSync();
  const [period, setPeriod] = useState<(typeof PERIODS)[number]>("month");
  const [all, setAll] = useState(false);
  const [start, end] = periodBounds(period, date);
  const roles = useAsync(() => data.roles(), [rev]);
  const list = useAsync(() => data.roleEntries(roleId, start), [roleId, start, rev]);
  useEffect(() => {
    window.scrollTo(0, 0); // в новом Chrome возвращает Promise, а эффект должен вернуть функцию или ничего
  }, []);

  const index = roles.data?.findIndex((r) => r.id === data.realId(roleId)) ?? -1;
  const role = roles.data?.[index];
  const color = role ? colorFor(role.color, index) : "var(--muted)";
  const entries = (list.data ?? []).filter((e) => e.day >= start && e.day <= end);
  const topics = byTopic(entries);
  const most = Math.max(1, ...topics.map((x) => x.minutes));
  const shown = all ? entries : entries.slice(0, SHORT);
  const fmt = (iso: string, options: Intl.DateTimeFormatOptions) =>
    new Date(`${iso}T00:00:00`).toLocaleDateString(t.locale, options);
  const short = (iso: string) => fmt(iso, { day: "numeric", month: "short" });

  return (
    <section className="stack history">
      <button className="link back" onClick={onBack}>
        ← {back}
      </button>
      {role && (
        <h2>
          <span aria-hidden="true">{roleEmojis(roles.data!).get(role.id)}</span> {role.name}
        </h2>
      )}
      <div className="seg">
        {PERIODS.map((p) => (
          <button
            key={p}
            className={p === period ? "active" : ""}
            aria-pressed={p === period}
            onClick={() => {
              setPeriod(p);
              setAll(false);
            }}
          >
            {p === "12weeks" ? t.history.weeks : t.wheel.period[p]}
          </button>
        ))}
      </div>

      {(list.error || roles.error) && <div className="error">{list.error || roles.error}</div>}

      {list.data && (
        <div className="card">
          <div className="total">{fmtMinutes(t, entries.reduce((sum, e) => sum + e.minutes, 0))}</div>
          <div className="muted small">
            {short(start)} – {short(end)} · {entries.length > 0 ? t.history.count(entries.length) : t.history.empty}
          </div>
          {topics.some((x) => x.name) && (
            <ul className="topics">
              {topics.map((x) => (
                <li key={x.name.toLowerCase()} className={x.name ? "" : "muted"}>
                  <span className="grow">{x.name || t.history.noNote}</span>
                  <span>{fmtMinutes(t, x.minutes)}</span>
                  <span className="track" aria-hidden="true">
                    <span style={{ width: `${(x.minutes / most) * 100}%`, background: x.name ? color : "var(--muted)" }} />
                  </span>
                </li>
              ))}
            </ul>
          )}
          {entries.length > 0 && <p className="muted small">{t.history.tip}</p>}
        </div>
      )}

      {shown.length > 0 && (
        <div className="card">
          <h3>{t.history.byDay}</h3>
          <ul className="list">
            {shown.map((e) => {
              const { topic, detail } = splitNote(e.note);
              return (
                <li key={e.id}>
                  <span className="date muted small">
                    {short(e.day)}
                    <br />
                    {fmt(e.day, { weekday: "short" })}
                  </span>
                  <span className={topic ? "grow" : "grow muted"}>
                    {topic ? <b>{topic}</b> : (detail ? "" : t.history.noNote)}
                    {detail && <span className="detail muted">{detail}</span>}
                  </span>
                  <span>{fmtMinutes(t, e.minutes)}</span>
                </li>
              );
            })}
          </ul>
          {entries.length > shown.length && (
            <button className="link more" onClick={() => setAll(true)}>
              {t.history.more(entries.length - shown.length)}
            </button>
          )}
        </div>
      )}
    </section>
  );
}
