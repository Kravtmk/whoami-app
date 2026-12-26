import { useState, type FormEvent } from "react";
import { DAY_MINUTES, fmtMinutes, isoDate, MINUTE_PRESETS, parseMinutes } from "../format";
import { useI18n } from "../i18n";
import { data, useSync } from "../store";
import { CATEGORIES, type RoleCategory, type Segment } from "../types";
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

  // роль, а если подходящей нет — категория
  const [picked, setPicked] = useState<number | RoleCategory | null>(null);
  const [note, setNote] = useState("");
  const [amount, setAmount] = useState("");
  const [hl, setHl] = useState("");
  const [msg, setMsg] = useState("");

  // новую роль могли выбрать до отправки: после неё номер другой
  const roleId = typeof picked === "number" ? data.realId(picked) : null;
  const category = typeof picked === "string" ? picked : null;
  const active = (roles.data ?? []).filter((r) => r.status !== "off");
  const roleIndex = new Map((roles.data ?? []).map((r, i) => [r.id, i]));
  // роль «Сон» уже есть среди ролей, вторая кнопка с тем же словом только путает
  const taken = new Set(active.map((r) => r.name.toLowerCase()));
  const categories = CATEGORIES.filter((c) => !taken.has(t.category[c].toLowerCase()));
  const roleColor = (id: number) => {
    const r = roles.data?.find((x) => x.id === id);
    return colorFor(r?.color ?? null, roleIndex.get(id) ?? id);
  };

  const segmentColor = (s: Segment) =>
    s.role_id !== null ? roleColor(s.role_id) : s.category ? noRoleColor(s.category) : "var(--muted)";

  async function add(minutes: number) {
    const target = roleId !== null ? { roleId } : category && { category, note: note.trim() || undefined };
    if (!target) {
      setMsg(t.day.pickRole);
      return;
    }
    setMsg("");
    try {
      day.setData(await data.addSegment(date, target, minutes));
      setAmount("");
      setNote("");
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
          {category && (
            <input placeholder={t.day.note} value={note} onChange={(e) => setNote(e.target.value)} maxLength={200} />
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
                <span className="grow">
                  {segmentName(t, s)}
                  {s.note && <span className="hint">{s.note}</span>}
                </span>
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
