import { useEffect, useState, type FormEvent } from "react";
import { useI18n } from "../i18n";
import { data } from "../store";
import { ask } from "../telegram";
import type { Calendar, PlanEvent, Role } from "../types";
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
  useEffect(() => {
    window.scrollTo(0, 0);
  }, []);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setMsg("");
    try {
      await action();
    } catch (e) {
      setMsg(errorText(t, e));
    } finally {
      setBusy(false);
    }
  }

  function connect(e: FormEvent) {
    e.preventDefault();
    void run(async () => {
      await data.connectCalendar(url);
      setUrl(""); // адрес секретный: на экране ему больше делать нечего
    });
  }

  async function disconnect() {
    if (await ask(t.calendar.confirmOff)) await run(data.disconnectCalendar);
  }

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
      {calendar.connected ? (
        <>
          <div className="card stack">
            <h3>{t.calendar.on}</h3>
            {calendar.problem && <div className="error">{calendar.problem}</div>}
            {calendar.fetched_at && (
              <p className="muted small">
                {t.calendar.updated(
                  new Date(calendar.fetched_at).toLocaleString(t.locale, {
                    day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
                  }),
                )}
              </p>
            )}
            <p className="small">{t.calendar.private}</p>
            <div className="ask-buttons">
              <button className="secondary" disabled={busy} onClick={() => void run(data.refreshCalendar)}>
                {busy ? t.calendar.connecting : t.calendar.update}
              </button>
              <button className="secondary" disabled={busy} onClick={() => void disconnect()}>
                {t.calendar.off}
              </button>
            </div>
            {msg && <div className="error" role="alert">{msg}</div>}
          </div>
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
        </>
      ) : (
        <>
          <form className="card stack" onSubmit={connect}>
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
            {msg && <div className="error" role="alert">{msg}</div>}
          </form>
          <div className="card small">{t.calendar.secret}</div>
        </>
      )}
    </section>
  );
}
