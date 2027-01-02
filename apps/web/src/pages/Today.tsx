import { useState, type FormEvent } from "react";
import DayPlan from "../DayPlan";
import CalendarPage from "./CalendarPage";
import RoleHistory from "./RoleHistory";
import WeekPlan from "./WeekPlan";
import { DAY_MINUTES, fmtMinutes, isoDate, MINUTE_PRESETS, parseMinutes } from "../format";
import { cleanNote, recentTopics } from "../history";
import { useI18n } from "../i18n";
import { periodBounds } from "../offline";
import { span } from "../plan";
import { data, useSync } from "../store";
import { CATEGORIES, type PlanEvent, type RoleCategory, type Segment } from "../types";
import { errorText, useAsync } from "../useAsync";
import { colorFor, noRoleColor, segmentName } from "../wheel";

interface Props {
  userId?: number;
  readOnly: boolean;
  who: string;
}

export default function Today({ userId, readOnly, who }: Props) {
  const { t } = useI18n();
  const [date, setDate] = useState(isoDate(new Date()));
  const { rev } = useSync();
  const changes = readOnly ? 0 : rev; // чужой день наши записи не меняют
  const day = useAsync(() => data.day(date, userId), [date, userId, changes]);
  const roles = useAsync(() => (readOnly ? Promise.resolve([]) : data.roles()), [readOnly, changes]);

  // план из календаря есть только у своего дня
  const calendar = useAsync(() => (readOnly ? Promise.resolve(null) : data.calendar()), [readOnly, changes]);
  const [view, setView] = useState<"day" | "week" | "calendar">("day");

  // роль, а если подходящей нет — категория
  const [picked, setPicked] = useState<number | RoleCategory | null>(null);
  const [note, setNote] = useState("");
  const [amount, setAmount] = useState("");
  const [hl, setHl] = useState("");
  const [msg, setMsg] = useState("");

  // подпись к уже внесённой записи
  const [editing, setEditing] = useState<{ id: number; note: string } | null>(null);
  // роль, историю которой открыли
  const [opened, setOpened] = useState<number | null>(null);

  // новую роль могли выбрать до отправки: после неё номер другой
  const roleId = typeof picked === "number" ? data.realId(picked) : null;
  const category = typeof picked === "string" ? picked : null;
  const recent = useAsync(
    () => (roleId === null ? Promise.resolve([]) : data.roleEntries(roleId, periodBounds("12weeks", isoDate(new Date()))[0])),
    [roleId, changes, day.data],
  );
  const topics = recentTopics(recent.data ?? []);
  const active = (roles.data ?? []).filter((r) => r.status !== "off");
  const roleIndex = new Map((roles.data ?? []).map((r, i) => [r.id, i]));
  // роль «Сон» уже есть среди ролей, вторая кнопка с тем же словом только путает
  const taken = new Set(active.map((r) => r.name.toLowerCase()));
  const categories = CATEGORIES.filter((c) => !taken.has(t.category[c].toLowerCase()));
  const roleColor = (id: number) => {
    const r = roles.data?.find((x) => x.id === id);
    return colorFor(r?.color ?? null, roleIndex.get(id) ?? id);
  };

  const segmentColor = (s: Pick<Segment, "role_id" | "category">) =>
    s.role_id !== null ? roleColor(s.role_id) : s.category ? noRoleColor(s.category) : "var(--muted)";

  async function add(minutes: number) {
    const target = roleId !== null ? { roleId } : category && { category };
    if (!target) {
      setMsg(t.day.pickRole);
      return;
    }
    setMsg("");
    try {
      day.setData(await data.addSegment(date, { ...target, note: cleanNote(note) || undefined }, minutes));
      setAmount("");
      setNote("");
    } catch (e) {
      setMsg(errorText(t, e));
    }
  }

  function submitAmount(e: FormEvent) {
    e.preventDefault();
    if (!amount.trim()) return; // Enter в подписи: минуты ещё не выбраны
    const m = parseMinutes(amount);
    if (m === null) setMsg(t.day.badAmount);
    else void add(m);
  }

  async function saveNote(e: FormEvent) {
    e.preventDefault();
    if (!editing) return;
    try {
      await data.setNote(date, editing.id, cleanNote(editing.note));
      setEditing(null);
      await day.reload();
    } catch (err) {
      setMsg(errorText(t, err));
    }
  }

  async function removeSegment(id: number) {
    try {
      await data.deleteSegment(date, id);
      // событие календаря без своей записи снова ждёт ответа
      await Promise.all([day.reload(), calendar.reload()]);
    } catch (e) {
      setMsg(errorText(t, e));
    }
  }

  async function addHighlight(e: FormEvent) {
    e.preventDefault();
    if (!hl.trim()) return;
    try {
      await data.addHighlight(date, hl.trim());
      setHl("");
      await day.reload();
    } catch (err) {
      setMsg(errorText(t, err));
    }
  }

  async function removeHighlight(id: number) {
    try {
      await data.deleteHighlight(date, id);
      await day.reload();
    } catch (e) {
      setMsg(errorText(t, e));
    }
  }

  if (opened !== null)
    return <RoleHistory roleId={opened} date={date} back={t.day.mine} onBack={() => setOpened(null)} />;

  const plan = calendar.data;
  const planColor = (x: Pick<PlanEvent, "role_id" | "category">) => segmentColor(x);
  if (view === "calendar" && plan)
    return (
      <CalendarPage
        calendar={plan}
        roles={roles.data ?? []}
        color={planColor}
        onBack={() => {
          setView("day");
          void calendar.reload();
        }}
      />
    );

  const pickedCategory = category ?? active.find((r) => r.id === roleId)?.category;
  const asleep = (s: Segment) =>
    (s.category ?? roles.data?.find((r) => r.id === s.role_id)?.category) === "sleep";

  const d = day.data;
  const tracked = d?.tracked_minutes ?? 0;

  return (
    <section className="stack">
      <div className="row between">
        <h2>{readOnly ? t.day.of(who) : view === "week" ? t.plan.myWeek : t.day.mine}</h2>
        <input type="date" value={date} onChange={(e) => e.target.value && setDate(e.target.value)} />
      </div>

      {plan?.connected && (
        <div className="seg plan-tabs">
          {(["day", "week"] as const).map((v) => (
            <button key={v} className={view === v ? "active" : ""} aria-pressed={view === v} onClick={() => setView(v)}>
              {t.plan[v]}
            </button>
          ))}
        </div>
      )}
      {plan?.problem && <div className="error">{plan.problem}</div>}

      {view === "week" && plan?.connected ? (
        <WeekPlan
          date={date}
          changes={changes}
          events={plan.events}
          roles={roles.data ?? []}
          color={planColor}
          onOpenDay={(d) => {
            setDate(d);
            setView("day");
          }}
        />
      ) : (
        dayView()
      )}
    </section>
  );

  function dayView() {
    return (
      <>
        {day.error && <div className="error">{day.error}</div>}

        {d && plan?.connected && roles.data && (
          <DayPlan
            key={date}
            date={date}
            events={plan.events.filter((e) => e.day === date)}
            segments={d.segments}
            roles={active}
            categories={categories}
            color={planColor}
            onChanged={async () => {
              await Promise.all([day.reload(), calendar.reload()]);
            }}
          />
        )}

        {d && (
          <div className="card">
            <div className="dayline" role="img" aria-label={t.day.lineLabel(fmtMinutes(t, tracked))}>
              {d.segments.map((s) => (
                <span
                  key={s.id}
                  style={{ width: `${(s.minutes / DAY_MINUTES) * 100}%`, background: segmentColor(s) }}
                  title={`${segmentName(t, s)}: ${fmtMinutes(t, s.minutes)}`}
                />
              ))}
            </div>
            <div className="row between muted small">
              <span>{t.day.logged(fmtMinutes(t, tracked))}</span>
              <span>{t.day.rest(fmtMinutes(t, d.unaccounted_minutes))}</span>
            </div>
          </div>
        )}

        {!readOnly && (
          <form className="card stack" onSubmit={submitAmount}>
            <div className="chips">
              {active.map((r) => (
                <button
                  type="button"
                  key={r.id}
                  className={roleId === r.id ? "chip active" : "chip"}
                  style={{ borderColor: roleColor(r.id) }}
                  onClick={() => setPicked(r.id)}
                >
                  {r.name}
                  {r.status === "paused" && <span className="muted"> · {t.day.paused}</span>}
                </button>
              ))}
              {roles.data && active.length === 0 && <span className="muted">{t.day.noRoles}</span>}
            </div>
            <div className="stack-tight">
              <div className="muted small">{t.day.orCategory}</div>
              <div className="chips">
                {categories.map((c) => (
                  <button
                    type="button"
                    key={c}
                    className={category === c ? "chip no-role active" : "chip no-role"}
                    style={{ borderColor: noRoleColor(c) }}
                    onClick={() => setPicked(c)}
                  >
                    {t.category[c]}
                  </button>
                ))}
              </div>
            </div>
            {pickedCategory && (
              <div className="stack-tight what">
                <label htmlFor="what">
                  <span>
                    <b>{t.day.what}</b> {t.day.whatOptional}
                  </span>
                </label>
                <input
                  id="what"
                  placeholder={t.day.whatExample[pickedCategory]}
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  maxLength={200}
                  autoComplete="off"
                />
                {topics.length > 0 && (
                  <>
                    <div className="muted small">{t.day.recent}</div>
                    <div className="chips">
                      {topics.map((x) => (
                        <button type="button" key={x} className="chip topic" onClick={() => setNote(`${x}, `)}>
                          {x}
                        </button>
                      ))}
                    </div>
                  </>
                )}
              </div>
            )}
            <div className="chips">
              {MINUTE_PRESETS.map((m) => (
                <button type="button" key={m} className="chip" onClick={() => void add(m)} disabled={picked === null}>
                  {fmtMinutes(t, m)}
                </button>
              ))}
            </div>
            <div className="row">
              <input
                placeholder={t.day.amount}
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                disabled={picked === null}
              />
              <button className="primary" disabled={picked === null || !amount.trim()}>
                {t.day.log}
              </button>
            </div>
            {msg && <div className="error">{msg}</div>}
          </form>
        )}

        {d && d.segments.length > 0 && (
          <div className="card">
            <h3>{t.day.entries}</h3>
            <ul className="list">
              {d.segments.map((s) => (
                <li key={s.id}>
                  <span className="dot" style={{ background: segmentColor(s) }} />
                  {!readOnly && s.role_id !== null ? (
                    <button
                      className="grow open-role"
                      onClick={() => setOpened(s.role_id)}
                      aria-label={[segmentName(t, s), s.note, t.history.open(segmentName(t, s))].filter(Boolean).join(". ")}
                    >
                      {segmentName(t, s)} <span className="go">›</span>
                      {s.start_min != null && <span className="hint">{span(s.start_min, s.start_min + s.minutes)}</span>}
                      {s.note && <span className="hint">{s.note}</span>}
                    </button>
                  ) : (
                    <span className="grow">
                      {segmentName(t, s)}
                      {s.start_min != null && <span className="hint">{span(s.start_min, s.start_min + s.minutes)}</span>}
                      {s.note && <span className="hint">{s.note}</span>}
                    </span>
                  )}
                  {!readOnly && editing?.id !== s.id && (s.note || !asleep(s)) && (
                    <button
                      className="link small"
                      onClick={() => setEditing({ id: s.id, note: s.note ?? "" })}
                      aria-label={s.note ? t.day.editNote : undefined}
                    >
                      {s.note ? "✎" : t.day.askWhat}
                    </button>
                  )}
                  <span>{fmtMinutes(t, s.minutes)}</span>
                  {s.source === "bot" && <span className="muted small">{t.day.viaBot}</span>}
                  {!readOnly && (
                    <button className="link" onClick={() => void removeSegment(s.id)} aria-label={t.remove}>
                      ✕
                    </button>
                  )}
                  {editing?.id === s.id && (
                    <form className="row edit-note" onSubmit={(e) => void saveNote(e)}>
                      <input
                        autoFocus
                        aria-label={t.day.what}
                        placeholder={t.day.what}
                        value={editing.note}
                        onChange={(e) => setEditing({ id: s.id, note: e.target.value })}
                        maxLength={200}
                      />
                      <button className="primary">{t.day.done}</button>
                    </form>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}

        {d && (
          <div className="card">
            <h3>{t.day.highlights}</h3>
            {d.highlights.length === 0 && <p className="muted small">{t.day.noHighlights}</p>}
            <ul className="list">
              {d.highlights.map((h) => (
                <li key={h.id}>
                  <span className="grow">{h.text}</span>
                  {!readOnly && (
                    <button className="link" onClick={() => void removeHighlight(h.id)} aria-label={t.remove}>
                      ✕
                    </button>
                  )}
                </li>
              ))}
            </ul>
            {!readOnly && (
              <form className="row" onSubmit={addHighlight}>
                <input placeholder={t.day.highlight} value={hl} onChange={(e) => setHl(e.target.value)} maxLength={500} />
                <button className="primary" disabled={!hl.trim()}>
                  {t.add}
                </button>
              </form>
            )}
          </div>
        )}
        {plan && (
          <button className="link back" onClick={() => setView("calendar")}>
            {plan.connected ? t.plan.connected : t.plan.connect} ›
          </button>
        )}
      </>
    );
  }
}
