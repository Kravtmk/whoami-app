import { useState, type FormEvent } from "react";
import { api, ApiError } from "../api";
import { useI18n } from "../i18n";
import { CATEGORIES, type Role, type RoleCategory, type RoleStatus } from "../types";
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
  const { data: roles, setData, error, reload } = useAsync(() => api.roles(), []);
  const [name, setName] = useState("");
  const [category, setCategory] = useState<RoleCategory>("other");
  const [msg, setMsg] = useState("");

  async function add(e: FormEvent) {
    e.preventDefault();
    setMsg("");
    try {
      await api.addRole({ name: name.trim(), category });
      setName("");
      await reload();
    } catch (err) {
      setMsg(errorText(t, err));
    }
  }

  async function patch(r: Role, change: { status: RoleStatus } | { category: RoleCategory }) {
    setMsg("");
    try {
      const upd = await api.patchRole(r.id, change);
      setData((roles ?? []).map((x) => (x.id === r.id ? upd : x)));
    } catch (err) {
      setMsg(errorText(t, err));
    }
  }

  async function remove(r: Role) {
    setMsg("");
    try {
      await api.deleteRole(r.id);
      await reload();
    } catch (err) {
      setMsg(
        err instanceof ApiError && err.status === 409
          ? t.roles.hasTime(r.name)
          : errorText(t, err),
      );
    }
  }

  return (
    <section className="stack">
      <h2>{t.tabs.roles}</h2>
      <p className="muted small">
        {t.roles.about}
      </p>
      {error && <div className="error">{error}</div>}
      <div className="card">
        <ul className="list">
          {(roles ?? []).map((r, i) => (
            <li key={r.id} className={r.status === "off" ? "muted" : ""}>
              <span className="dot" style={{ background: colorFor(r.color, i) }} />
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
