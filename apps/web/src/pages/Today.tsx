import { useState, type FormEvent } from "react";
import { DAY_MINUTES, fmtMinutes, isoDate, MINUTE_PRESETS, parseMinutes } from "../format";
import { useI18n } from "../i18n";
import { data, useSync } from "../store";
import { errorText, useAsync } from "../useAsync";
import { colorFor } from "../wheel";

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

  const [picked, setRoleId] = useState<number | "">("");
  const [amount, setAmount] = useState("");
  const [hl, setHl] = useState("");
  const [msg, setMsg] = useState("");

  // новую роль могли выбрать до отправки: после неё номер другой
  const roleId = picked === "" ? "" : data.realId(picked);
  const active = (roles.data ?? []).filter((r) => r.status !== "off");
  const roleIndex = new Map((roles.data ?? []).map((r, i) => [r.id, i]));
  const roleColor = (id: number) => {
    const r = roles.data?.find((x) => x.id === id);
    return colorFor(r?.color ?? null, roleIndex.get(id) ?? id);
  };

  async function add(minutes: number) {
    if (roleId === "") {
      setMsg(t.day.pickRole);
      return;
    }
    setMsg("");
    try {
      day.setData(await data.addSegment(date, roleId, minutes));
      setAmount("");
    } catch (e) {
      setMsg(errorText(t, e));
    }
  }

  function submitAmount(e: FormEvent) {
    e.preventDefault();
    const m = parseMinutes(amount);
    if (m === null) setMsg(t.day.badAmount);
    else void add(m);
  }

  async function removeSegment(id: number) {
    try {
      await data.deleteSegment(date, id);
      await day.reload();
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

  const d = day.data;
  const tracked = d?.tracked_minutes ?? 0;

  return (
    <section className="stack">
      <div className="row between">
        <h2>{readOnly ? t.day.of(who) : t.day.mine}</h2>
        <input type="date" value={date} onChange={(e) => e.target.value && setDate(e.target.value)} />
      </div>

      {day.error && <div className="error">{day.error}</div>}

      {d && (
        <div className="card">
          <div className="dayline" role="img" aria-label={t.day.lineLabel(fmtMinutes(t, tracked))}>
            {d.segments.map((s) => (
              <span
                key={s.id}
                style={{ width: `${(s.minutes / DAY_MINUTES) * 100}%`, background: roleColor(s.role_id) }}
                title={`${s.role_name}: ${fmtMinutes(t, s.minutes)}`}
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
                onClick={() => setRoleId(r.id)}
              >
                {r.name}
                {r.status === "paused" && <span className="muted"> · {t.day.paused}</span>}
              </button>
            ))}
            {roles.data && active.length === 0 && <span className="muted">{t.day.noRoles}</span>}
          </div>
          <div className="chips">
            {MINUTE_PRESETS.map((m) => (
              <button type="button" key={m} className="chip" onClick={() => void add(m)} disabled={roleId === ""}>
                {fmtMinutes(t, m)}
              </button>
            ))}
          </div>
          <div className="row">
            <input
              placeholder={t.day.amount}
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              disabled={roleId === ""}
            />
            <button className="primary" disabled={roleId === "" || !amount.trim()}>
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
                <span className="dot" style={{ background: roleColor(s.role_id) }} />
                <span className="grow">{s.role_name}</span>
                <span>{fmtMinutes(t, s.minutes)}</span>
                {s.source === "bot" && <span className="muted small">{t.day.viaBot}</span>}
                {!readOnly && (
                  <button className="link" onClick={() => void removeSegment(s.id)} aria-label={t.remove}>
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
    </section>
  );
}
