import { useState, type FormEvent } from "react";
import { ApiError } from "../api";
import { ROLE_EMOJI, roleEmojis } from "../emoji";
import { useI18n } from "../i18n";
import { data, useSync } from "../store";
import { CATEGORIES, type Role, type RoleCategory, type RoleStatus } from "../types";
import { idealTotal } from "../sheet";
import { errorText, useAsync } from "../useAsync";
import { colorFor } from "../wheel";

const STATUSES: RoleStatus[] = ["on", "paused", "off"];

function CategoryOptions() {
  const { t } = useI18n();
  return CATEGORIES.map((c) => (
    <option key={c} value={c}>
      {t.category[c]}
    </option>
  ));
}

export default function Roles() {
  const { t } = useI18n();
  const { rev } = useSync();
  const { data: roles, setData, error, reload } = useAsync(() => data.roles(), [rev]);
  const [name, setName] = useState("");
  const [category, setCategory] = useState<RoleCategory>("other");
  const [msg, setMsg] = useState("");

  async function add(e: FormEvent) {
    e.preventDefault();
    setMsg("");
    try {
      await data.addRole(name.trim(), category);
      setName("");
      await reload();
    } catch (err) {
      setMsg(errorText(t, err));
    }
  }

  async function patch(r: Role, change: Partial<Pick<Role, "status" | "category" | "emoji" | "ideal">>) {
    setMsg("");
    try {
      const upd = await data.patchRole(r.id, change);
      setData((prev) => (prev ?? []).map((x) => (x.id === r.id ? upd : x)));
    } catch (err) {
      setMsg(errorText(t, err));
    }
  }

  async function remove(r: Role) {
    setMsg("");
    try {
      await data.deleteRole(r.id);
      await reload();
    } catch (err) {
      setMsg(
        err instanceof ApiError && err.status === 409
          ? t.roles.hasTime(r.name)
          : errorText(t, err),
      );
    }
  }

  function saveIdeal(r: Role, input: HTMLInputElement) {
    const text = input.value.trim();
    const value = text === "" ? null : Number(text);
    if (value !== null && (!Number.isInteger(value) || value < 0 || value > 100)) {
      input.value = String(r.ideal ?? "");
      setMsg(t.roles.badIdeal);
    } else if (value !== r.ideal) void patch(r, { ideal: value });
  }

  const emojis = roleEmojis(roles ?? []);
  const total = idealTotal(roles ?? []);

  return (
    <section className="stack">
      <h2>{t.tabs.roles}</h2>
      <p className="muted small">
        {t.roles.about}
      </p>
      {error && <div className="error">{error}</div>}
      <div className="card">
        <p className="hint">
          {t.roles.idealAbout} {total > 100 ? t.roles.idealOver(String(total)) : total > 0 && t.roles.idealSum(String(total), String(100 - total))}
        </p>
        <p className="hint">{t.roles.emojiAbout}</p>
        <ul className="list">
          {(roles ?? []).map((r, i) => (
            <li key={r.id} className={r.status === "off" ? "muted" : ""}>
              <span className="dot" style={{ background: colorFor(r.color, i) }} />
              <select
                className="emoji"
                value={r.emoji ?? ""}
                onChange={(e) => void patch(r, { emoji: e.target.value || null })}
                aria-label={t.roles.emojiOf(r.name)}
                title={t.roles.emojiOf(r.name)}
              >
                {/* пусто — подобранное само; своё и выбранное через API показываем первым */}
                <option value="">{emojis.get(r.id) === r.emoji ? t.roles.emojiAuto : emojis.get(r.id)}</option>
                {r.emoji && <option value={r.emoji}>{r.emoji}</option>}
                {CATEGORIES.map((c) => (
                  <optgroup key={c} label={t.category[c]}>
                    {ROLE_EMOJI[c].filter((e) => e !== r.emoji).map((e) => (
                      <option key={e} value={e}>{e}</option>
                    ))}
                  </optgroup>
                ))}
              </select>
              <span className="grow">
                {r.name}{" "}
                <select
                  className="category"
                  value={r.category}
                  onChange={(e) => void patch(r, { category: e.target.value as RoleCategory })}
                  aria-label={t.roles.categoryOf(r.name)}
                >
                  <CategoryOptions />
                </select>
              </span>
              <label className="ideal-input" title={t.roles.ideal}>
                <input
                  key={r.ideal}
                  inputMode="numeric"
                  maxLength={3}
                  defaultValue={r.ideal ?? ""}
                  placeholder="–"
                  aria-label={t.roles.idealOf(r.name)}
                  onBlur={(e) => saveIdeal(r, e.currentTarget)}
                  onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
                />
                %
              </label>
              <div className="seg small">
                {STATUSES.map((s) => (
                  <button key={s} className={r.status === s ? "active" : ""} onClick={() => void patch(r, { status: s })}>
                    {t.status[s]}
                  </button>
                ))}
              </div>
              <button className="link" onClick={() => void remove(r)} aria-label={t.roles.delete(r.name)}>
                ✕
              </button>
            </li>
          ))}
        </ul>
        <form className="row wrap" onSubmit={add}>
          <input placeholder={t.roles.placeholder} value={name} onChange={(e) => setName(e.target.value)} maxLength={50} />
          <select value={category} onChange={(e) => setCategory(e.target.value as RoleCategory)} aria-label={t.roles.category}>
            <CategoryOptions />
          </select>
          <button className="primary" disabled={!name.trim()}>
            {t.add}
          </button>
        </form>
        {msg && <div className="error">{msg}</div>}
      </div>
    </section>
  );
}
