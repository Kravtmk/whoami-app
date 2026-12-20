import { useState, type FormEvent } from "react";
import { api } from "../api";
import { DAY_MINUTES, fmtMinutes, isoDate, MINUTE_PRESETS, parseMinutes } from "../format";
import { errorText, useAsync } from "../useAsync";
import { colorFor } from "../wheel";

interface Props {
  userId?: number;
  readOnly: boolean;
  who: string;
}

export default function Today({ userId, readOnly, who }: Props) {
  const [date, setDate] = useState(isoDate(new Date()));
  const day = useAsync(() => api.day(date, userId), [date, userId]);
  const roles = useAsync(() => (readOnly ? Promise.resolve([]) : api.roles()), [readOnly]);

  const [roleId, setRoleId] = useState<number | "">("");
  const [amount, setAmount] = useState("");
  const [hl, setHl] = useState("");
  const [msg, setMsg] = useState("");

  const active = (roles.data ?? []).filter((r) => r.status !== "off");
  const roleIndex = new Map((roles.data ?? []).map((r, i) => [r.id, i]));
  const roleColor = (id: number) => {
    const r = roles.data?.find((x) => x.id === id);
    return colorFor(r?.color ?? null, roleIndex.get(id) ?? id);
  };

  async function add(minutes: number) {
    if (roleId === "") {
      setMsg("Сначала выбери роль");
      return;
    }
    setMsg("");
    try {
      day.setData(await api.addSegment(date, roleId, minutes));
      setAmount("");
    } catch (e) {
      setMsg(errorText(e));
    }
  }

  function submitAmount(e: FormEvent) {
    e.preventDefault();
    const m = parseMinutes(amount);
    if (m === null) setMsg("Не понял, сколько это. Примеры: 40, 1:30, 2ч, 1ч15");
    else void add(m);
  }

  async function removeSegment(id: number) {
    try {
      await api.deleteSegment(date, id);
      await day.reload();
    } catch (e) {
      setMsg(errorText(e));
    }
  }

  async function addHighlight(e: FormEvent) {
    e.preventDefault();
    if (!hl.trim()) return;
    try {
      await api.addHighlight(date, hl.trim());
      setHl("");
      await day.reload();
    } catch (err) {
      setMsg(errorText(err));
    }
  }

  async function removeHighlight(id: number) {
    try {
      await api.deleteHighlight(date, id);
      await day.reload();
    } catch (e) {
      setMsg(errorText(e));
    }
  }

  const d = day.data;
  const tracked = d?.tracked_minutes ?? 0;

  return (
    <section className="stack">
      <div className="row between">
        <h2>{readOnly ? `День: ${who}` : "Мой день"}</h2>
        <input type="date" value={date} onChange={(e) => e.target.value && setDate(e.target.value)} />
      </div>

      {day.error && <div className="error">{day.error}</div>}

      {d && (
        <div className="card">
          <div className="dayline" role="img" aria-label={`Внесено ${fmtMinutes(tracked)} из 24 ч`}>
            {d.segments.map((s) => (
              <span
                key={s.id}
                style={{ width: `${(s.minutes / DAY_MINUTES) * 100}%`, background: roleColor(s.role_id) }}
                title={`${s.role_name}: ${fmtMinutes(s.minutes)}`}
              />
            ))}
          </div>
          <div className="row between muted small">
            <span>Внесено {fmtMinutes(tracked)}</span>
            <span>Не внесено {fmtMinutes(d.unaccounted_minutes)}</span>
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
                onClick={() => setRoleId(r.id)}
              >
                {r.name}
                {r.status === "paused" && <span className="muted"> · пауза</span>}
              </button>
            ))}
            {roles.data && active.length === 0 && <span className="muted">Нет включённых ролей. Добавь их во вкладке «Роли».</span>}
          </div>
          <div className="chips">
            {MINUTE_PRESETS.map((m) => (
              <button type="button" key={m} className="chip" onClick={() => void add(m)} disabled={roleId === ""}>
                {fmtMinutes(m)}
              </button>
            ))}
          </div>
          <div className="row">
            <input
              placeholder="или напиши: 40, 1:30, 2ч"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              disabled={roleId === ""}
            />
            <button className="primary" disabled={roleId === "" || !amount.trim()}>
              Внести
            </button>
          </div>
          {msg && <div className="error">{msg}</div>}
        </form>
      )}

      {d && d.segments.length > 0 && (
        <div className="card">
          <h3>Отрезки</h3>
          <ul className="list">
            {d.segments.map((s) => (
              <li key={s.id}>
                <span className="dot" style={{ background: roleColor(s.role_id) }} />
                <span className="grow">{s.role_name}</span>
                <span>{fmtMinutes(s.minutes)}</span>
                {s.source === "bot" && <span className="muted small">бот</span>}
                {!readOnly && (
                  <button className="link" onClick={() => void removeSegment(s.id)} aria-label="Убрать">
                    ✕
                  </button>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {d && (
        <div className="card">
          <h3>Хайлайты</h3>
          {d.highlights.length === 0 && <p className="muted small">Пока нет. Например: «50 отжиманий».</p>}
          <ul className="list">
            {d.highlights.map((h) => (
              <li key={h.id}>
                <span className="grow">{h.text}</span>
                {!readOnly && (
                  <button className="link" onClick={() => void removeHighlight(h.id)} aria-label="Убрать">
                    ✕
                  </button>
                )}
              </li>
            ))}
          </ul>
          {!readOnly && (
            <form className="row" onSubmit={addHighlight}>
              <input placeholder="Что было важного" value={hl} onChange={(e) => setHl(e.target.value)} maxLength={500} />
              <button className="primary" disabled={!hl.trim()}>
                Добавить
              </button>
            </form>
          )}
        </div>
      )}
    </section>
  );
}
