import { useState, type FormEvent } from "react";
import { api, ApiError } from "../api";
import { CATEGORY_LABEL, STATUS_LABEL, type Role, type RoleCategory, type RoleStatus } from "../types";
import { errorText, useAsync } from "../useAsync";
import { colorFor } from "../wheel";

const STATUSES: RoleStatus[] = ["on", "paused", "off"];

export default function Roles() {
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
      setMsg(errorText(err));
    }
  }

  async function setStatus(r: Role, status: RoleStatus) {
    setMsg("");
    try {
      const upd = await api.patchRole(r.id, { status });
      setData((roles ?? []).map((x) => (x.id === r.id ? upd : x)));
    } catch (err) {
      setMsg(errorText(err));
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
          ? `У роли «${r.name}» уже есть время. Её можно выключить, история сохранится.`
          : errorText(err),
      );
    }
  }

  return (
    <section className="stack">
      <h2>Роли</h2>
      <p className="muted small">
        Вкл — роль в колесе. Пауза — время можно вносить, но в колесо не идёт. Выкл — сейчас не часть тебя.
      </p>
      {error && <div className="error">{error}</div>}
      <div className="card">
        <ul className="list">
          {(roles ?? []).map((r, i) => (
            <li key={r.id} className={r.status === "off" ? "muted" : ""}>
              <span className="dot" style={{ background: colorFor(r.color, i) }} />
              <span className="grow">
                {r.name} <span className="muted small">{CATEGORY_LABEL[r.category]}</span>
              </span>
              <div className="seg small">
                {STATUSES.map((s) => (
                  <button key={s} className={r.status === s ? "active" : ""} onClick={() => void setStatus(r, s)}>
                    {STATUS_LABEL[s]}
                  </button>
                ))}
              </div>
              <button className="link" onClick={() => void remove(r)} aria-label={`Удалить ${r.name}`}>
                ✕
              </button>
            </li>
          ))}
        </ul>
        <form className="row wrap" onSubmit={add}>
          <input placeholder="Новая роль: Папа, Разработчик, Бегун…" value={name} onChange={(e) => setName(e.target.value)} maxLength={50} />
          <select value={category} onChange={(e) => setCategory(e.target.value as RoleCategory)} aria-label="Категория">
            {Object.entries(CATEGORY_LABEL).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
          <button className="primary" disabled={!name.trim()}>
            Добавить
          </button>
        </form>
        {msg && <div className="error">{msg}</div>}
      </div>
    </section>
  );
}
