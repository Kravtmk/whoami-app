import { useEffect, useState, type FormEvent } from "react";
import { useI18n } from "../i18n";
import { data } from "../store";
import { ask } from "../telegram";
import { CATEGORIES, type Calendar, type OneCalendar, type PlanEvent, type Role, type RoleCategory } from "../types";
import { errorText } from "../useAsync";

interface Props {
  calendar: Calendar;
  roles: Role[];
  color: (x: Pick<PlanEvent, "role_id" | "category">) => string;
  onBack: () => void;
}

/** Подключить Гугл Календарь по закрытой ссылке, посмотреть, что запомнилось, отключить. */
export default function CalendarPage({ calendar, roles, color, onBack }: Props) {
  const { t } = useI18n();
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [linkMsg, setLinkMsg] = useState("");
  useEffect(() => {
    window.scrollTo(0, 0);
  }, []);

  async function run(action: () => Promise<void>, say = setMsg) {
    setBusy(true);
    setMsg("");
    setLinkMsg("");
    try {
      await action();
    } catch (e) {
      say(errorText(t, e));
    } finally {
      setBusy(false);
    }
  }

  function connect(e: FormEvent) {
    e.preventDefault();
    void run(async () => {
      await data.connectCalendar(url);
      setUrl(""); // адрес секретный: на экране ему больше делать нечего
    }, setLinkMsg);
  }

  const calendars = calendar.calendars ?? [];
  const active = roles.filter((r) => r.status !== "off");
  const nameOf = (c: OneCalendar) => c.name ?? t.calendar.noName;

  async function disconnect(c: OneCalendar) {
    if (await ask(t.calendar.confirmOff(nameOf(c)))) await run(() => data.disconnectCalendar(c.id));
  }

  /** «r12» — роль, «work» — категория, пусто — не подсказывать. */
  const hintOf = (c: OneCalendar) =>
    c.category ?? (active.some((r) => r.id === c.role_id) ? `r${c.role_id}` : "");
  const setHint = (c: OneCalendar, value: string) =>
    void run(() =>
      data.hintCalendar(
        c.id,
        !value ? {} : /^r\d+$/.test(value) ? { role_id: Number(value.slice(1)) } : { category: value as RoleCategory },
      ),
    );

  const topics = calendar.topics.flatMap((x) => {
    const name = x.category ? t.category[x.category] : roles.find((r) => r.id === x.role_id)?.name;
    return name ? [{ ...x, name }] : [];
  });

  return (
    <section className="stack">
      <button className="link back" onClick={onBack}>
        ← {t.day.mine}
      </button>
      <h2>{t.calendar.title}</h2>
      {msg && <div className="error" role="alert">{msg}</div>}
      {calendars.map((c) => (
        <div className="card stack" key={c.id}>
          <div className="row calendar-head">
            <h3>{nameOf(c)}</h3>
            <button className="link" disabled={busy} onClick={() => void disconnect(c)}>
              {t.calendar.off}
            </button>
          </div>
          {c.problem && <div className="error">{c.problem}</div>}
          <label className="calendar-hint">
            {t.calendar.hint}
            <select value={hintOf(c)} disabled={busy} onChange={(e) => setHint(c, e.target.value)}>
              <option value="">{t.calendar.noHint}</option>
              <optgroup label={t.calendar.hintRoles}>
                {active.map((r) => (
                  <option key={r.id} value={`r${r.id}`}>{r.name}</option>
                ))}
              </optgroup>
              <optgroup label={t.calendar.hintCategories}>
                {CATEGORIES.map((x) => (
                  <option key={x} value={x}>{t.category[x]}</option>
                ))}
              </optgroup>
            </select>
          </label>
          {c.fetched_at && (
            <p className="muted small">
              {t.calendar.updated(
                new Date(c.fetched_at).toLocaleString(t.locale, {
                  day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
                }),
              )}
            </p>
          )}
        </div>
      ))}
      {calendar.connected && (
        <>
          <button className="secondary" disabled={busy} onClick={() => void run(data.refreshCalendar)}>
            {busy ? t.calendar.connecting : t.calendar.update}
          </button>
          <p className="small">{t.calendar.private}</p>
        </>
      )}
      <form className="card stack" onSubmit={connect}>
        {calendar.connected && <h3>{t.calendar.more}</h3>}
        <p className="muted small">{t.calendar.moreAbout}</p>
        <ol className="steps">
          <li>{t.calendar.step1}</li>
          <li>{t.calendar.step2}</li>
          <li>{t.calendar.step3}</li>
        </ol>
        <input
          aria-label={t.calendar.address}
          placeholder="https://calendar.google.com/…"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          autoComplete="off"
          autoCapitalize="off"
          spellCheck={false}
        />
        <button className="primary" disabled={busy || !url.trim()}>
          {busy ? t.calendar.connecting : t.calendar.connect}
        </button>
        {linkMsg && <div className="error" role="alert">{linkMsg}</div>}
        <p className="muted small">{t.calendar.secret}</p>
      </form>
      {calendar.connected && (
        <div className="card">
          <h3>{t.calendar.words}</h3>
          <p className="muted small">{t.calendar.wordsAbout}</p>
          {topics.length === 0 && <p className="small">{t.calendar.noWords}</p>}
          <ul className="list">
            {topics.map((x) => (
              <li key={x.word}>
                <span className="grow">{x.word}</span>
                <span className="dot" style={{ background: color(x) }} />
                <span>{x.name}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
