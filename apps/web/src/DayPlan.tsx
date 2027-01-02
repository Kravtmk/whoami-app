import { useEffect, useState, type CSSProperties, type FormEvent } from "react";
import { fmtMinutes, isoDate } from "./format";
import { useI18n } from "./i18n";
import { clock, hoursShown, inputTime, parseSpan, span, toAsk, withLanes, type Now } from "./plan";
import { data } from "./store";
import type { Answer, PlanEvent, Role, RoleCategory, Segment } from "./types";
import { errorText } from "./useAsync";

/** высота часа: в час входит время и название в две строки */
const HOUR = 58;

export const blockColor = (color: string) => ({ "--block": color }) as CSSProperties;

function currentTime(): Now {
  const d = new Date();
  return { day: isoDate(d), minute: d.getHours() * 60 + d.getMinutes() };
}

/** Текущее время, раз в минуту: событие закончилось — пора спросить. */
export function useNow(): Now {
  const [now, setNow] = useState(currentTime);
  useEffect(() => {
    const timer = setInterval(() => setNow(currentTime()), 60_000);
    return () => clearInterval(timer);
  }, []);
  return now;
}

type Target = Pick<PlanEvent, "role_id" | "category">;

interface Props {
  date: string;
  events: PlanEvent[];
  segments: Segment[];
  roles: Role[];
  categories: RoleCategory[];
  color: (x: Target) => string;
  onChanged: () => Promise<void>;
}

/** План и факт одного дня по часам, сверху вопросы о том, что уже закончилось. */
export default function DayPlan({ date, events, segments, roles, categories, color, onChanged }: Props) {
  const { t } = useI18n();
  const now = useNow();
  // роль, которую выбрали вместо догадки
  const [picks, setPicks] = useState<Record<number, Target>>({});
  const [picking, setPicking] = useState<number | null>(null);
  const [fixing, setFixing] = useState<{ id: number; from: string; to: string } | null>(null);
  const [answered, setAnswered] = useState<PlanEvent[]>([]);
  const [msg, setMsg] = useState<{ id: number; text: string } | null>(null);

  const targetOf = (e: PlanEvent): Target => picks[e.id] ?? e;
  const known = (x: Target) => x.category !== null || roles.some((r) => r.id === x.role_id);
  const nameOf = (x: Target) =>
    x.category ? t.category[x.category] : (roles.find((r) => r.id === x.role_id)?.name ?? "");

  async function send(e: PlanEvent, answer: Answer) {
    setMsg(null);
    try {
      await data.answerEvent(e, answer);
      setFixing(null);
      setPicking(null);
      setAnswered((list) => [...list.filter((x) => x.id !== e.id), ...(answer === "reset" ? [] : [e])]);
      await onChanged();
    } catch (err) {
      setMsg({ id: e.id, text: errorText(t, err) });
    }
  }

  function done(e: PlanEvent, time: { start: number; minutes: number }) {
    const { role_id, category } = targetOf(e);
    void send(e, { ...time, ...(category ? { category } : { roleId: role_id! }) });
  }

  function saveTime(ev: FormEvent, e: PlanEvent) {
    ev.preventDefault();
    const time = parseSpan(fixing!.from, fixing!.to);
    if (time) done(e, time);
    else setMsg({ id: e.id, text: t.plan.badTime });
  }

  function pick(e: PlanEvent, target: Target) {
    setPicks({ ...picks, [e.id]: target });
    setPicking(null);
  }

  const ask = toAsk(events, now);
  // кнопки ролей занимают много места, поэтому раскрыты только у одного события
  const open = ask.some((e) => e.id === picking) ? picking : ask.find((e) => !known(targetOf(e)))?.id;
  const skipped = events.filter((e) => e.skipped);
  const last = answered.filter((e) => e.day === date).at(-1);
  const planned = withLanes(events.map((e) => ({ start: e.start_min, end: e.end_min, event: e })));
  const fact = withLanes(
    segments.flatMap((s) =>
      s.start_min == null ? [] : [{ start: s.start_min, end: s.start_min + s.minutes, segment: s }],
    ),
  );
  const [first, until] = hoursShown([...planned, ...fact]);
  const place = (x: { start: number; end: number; lane: number; lanes: number }, c: string): CSSProperties => ({
    ...blockColor(c),
    top: ((x.start - first * 60) / 60) * HOUR + 1,
    height: Math.max(17, ((x.end - x.start) / 60) * HOUR - 2),
    left: `${(x.lane / x.lanes) * 100}%`,
    width: `${100 / x.lanes}%`,
  });
  /** В узком или низком блоке место есть только для начала и названия. */
  const at = (x: { start: number; end: number; lanes: number }) =>
    x.lanes > 1 || low(x) ? clock(x.start) : span(x.start, x.end);
  const low = (x: { start: number; end: number }) => (x.end - x.start < 45 ? " low" : "");
  const sum = (list: { start: number; end: number }[]) => list.reduce((s, x) => s + x.end - x.start, 0);

  return (
    <>
      {ask.length > 0 && (
        <div className="card">
          <h3>{t.plan.ask}</h3>
          {ask.map((e) => {
            const target = targetOf(e);
            const ready = known(target);
            const title = e.title || t.plan.untitled;
            const choose = open === e.id;
            return (
              <div className="ask-event" key={e.id}>
                <div className="ask-what">
                  <div className="ask-time">
                    <b>{clock(e.start_min)}</b>
                    <br />
                    <span className="muted">{clock(e.end_min)}</span>
                  </div>
                  <div className="grow">
                    <b>{title}</b>
                    <br />
                    <button
                      className="ask-role"
                      aria-label={`${ready ? nameOf(target) : t.plan.whichRole} ${t.plan.changeRole(title)}`}
                      aria-expanded={choose}
                      onClick={() => setPicking(choose ? null : e.id)}
                    >
                      {ready && <span className="dot" style={{ background: color(target) }} />}
                      {ready ? nameOf(target) : t.plan.whichRole} ›
                    </button>
                  </div>
                </div>
                {choose && (
                  <div className="chips">
                    {roles.map((r) => (
                      <button
                        key={r.id}
                        className="chip"
                        style={{ borderColor: color({ role_id: r.id, category: null }) }}
                        onClick={() => pick(e, { role_id: r.id, category: null })}
                      >
                        {r.name}
                      </button>
                    ))}
                    {categories.map((c) => (
                      <button
                        key={c}
                        className="chip no-role"
                        style={{ borderColor: color({ role_id: null, category: c }) }}
                        onClick={() => pick(e, { role_id: null, category: c })}
                      >
                        {t.category[c]}
                      </button>
                    ))}
                  </div>
                )}
                {fixing?.id === e.id ? (
                  <form className="ask-time-form" onSubmit={(ev) => saveTime(ev, e)}>
                    <label>
                      {t.plan.from}
                      <input type="time" required value={fixing.from} onChange={(ev) => setFixing({ ...fixing, from: ev.target.value })} />
                    </label>
                    <label>
                      {t.plan.to}
                      <input type="time" required value={fixing.to} onChange={(ev) => setFixing({ ...fixing, to: ev.target.value })} />
                    </label>
                    <button className="primary" disabled={!ready}>
                      {t.day.done}
                    </button>
                  </form>
                ) : (
                  <div className="ask-buttons">
                    {ready && (
                      <>
                        <button
                          className="primary"
                          onClick={() => done(e, { start: e.start_min, minutes: e.end_min - e.start_min })}
                        >
                          {t.plan.happened}
                        </button>
                        <button
                          className="secondary"
                          onClick={() => setFixing({ id: e.id, from: inputTime(e.start_min), to: inputTime(e.end_min) })}
                        >
                          {t.plan.otherTime}
                        </button>
                      </>
                    )}
                    <button className="secondary" onClick={() => void send(e, "skip")}>
                      {t.plan.skipped}
                    </button>
                  </div>
                )}
                {msg?.id === e.id && (
                  <div className="error" role="alert">
                    {msg.text}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      <div className="card">
        {planned.length + fact.length === 0 ? (
          <p className="muted small">{t.plan.none}</p>
        ) : (
          <>
            <div className="hours-head">
              <span />
              <div>
                <h3>{t.plan.planned}</h3>
                <span className="muted small">{planned.length ? fmtMinutes(t, sum(planned)) : t.plan.empty}</span>
              </div>
              <div>
                <h3>{t.plan.fact}</h3>
                <span className="muted small">{fact.length ? fmtMinutes(t, sum(fact)) : t.plan.empty}</span>
              </div>
            </div>
            <div className="hours" style={{ height: (until - first) * HOUR + 10 }}>
              {Array.from({ length: until - first + 1 }, (_, i) => (
                <div className="hour" key={i} style={{ top: i * HOUR }} aria-hidden="true">
                  <span>{clock((first + i) * 60)}</span>
                </div>
              ))}
              <div className="column planned" role="group" aria-label={t.plan.planned}>
                {planned.map((x) => {
                  const title = x.event.title || t.plan.untitled;
                  const target = targetOf(x.event);
                  return (
                    <div
                      key={x.event.id}
                      className={`block${low(x)}${x.event.skipped ? " skipped" : ""}`}
                      style={place(x, x.event.skipped || (target.role_id === null && !target.category) ? "var(--muted)" : color(target))}
                      title={`${span(x.start, x.end)} ${title}`}
                    >
                      <span className="at">{at(x)}</span> <b>{title}</b>
                    </div>
                  );
                })}
              </div>
              <div className="column fact" role="group" aria-label={t.plan.fact}>
                {fact.map((x) => {
                  const title = x.segment.note || x.segment.role_name || "";
                  return (
                    <div
                      key={x.segment.id}
                      className={`block${low(x)}`}
                      style={place(x, color({ role_id: x.segment.role_id, category: x.segment.category ?? null }))}
                      title={`${span(x.start, x.end)} ${title}`}
                    >
                      <span className="at">{at(x)}</span> <b>{title}</b>
                    </div>
                  );
                })}
              </div>
              {date === now.day && now.minute >= first * 60 && now.minute <= until * 60 && (
                <div className="now" style={{ top: ((now.minute - first * 60) / 60) * HOUR }} aria-hidden="true" />
              )}
            </div>
          </>
        )}
        {skipped.length > 0 && (
          <ul className="list skipped-list">
            {skipped.map((e) => (
              <li key={e.id}>
                <span className="grow">
                  {e.title || t.plan.untitled}
                  <span className="hint">{t.plan.didNot}</span>
                </span>
                <button className="link" onClick={() => void send(e, "reset")}>
                  {t.plan.takeBack}
                </button>
              </li>
            ))}
          </ul>
        )}
        {last && (
          <button className="link" onClick={() => void send(last, "reset")}>
            {t.plan.undo}
          </button>
        )}
      </div>
    </>
  );
}
