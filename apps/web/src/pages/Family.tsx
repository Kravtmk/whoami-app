import { useState, type FormEvent } from "react";
import { api } from "../api";
import type { Household, LinkCode, User } from "../types";
import { errorText } from "../useAsync";

interface Props {
  me: User;
  household: Household;
  onChanged: () => Promise<void>;
}

export default function Family({ me, household, onChanged }: Props) {
  const [name, setName] = useState("");
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [isAdmin, setIsAdmin] = useState(false);
  const [msg, setMsg] = useState("");
  const [code, setCode] = useState<LinkCode | null>(null);

  async function addMember(e: FormEvent) {
    e.preventDefault();
    setMsg("");
    try {
      await api.addMember({ name, login, password, is_admin: isAdmin, timezone: me.timezone });
      setName("");
      setLogin("");
      setPassword("");
      setIsAdmin(false);
      setMsg(`Готово. Логин для входа: ${login.toLowerCase()}`);
      await onChanged();
    } catch (err) {
      setMsg(errorText(err));
    }
  }

  async function getCode() {
    setMsg("");
    try {
      setCode(await api.linkCode());
    } catch (err) {
      setMsg(errorText(err));
    }
  }

  async function unlink() {
    try {
      await api.unlinkTelegram();
      setCode(null);
      await onChanged();
    } catch (err) {
      setMsg(errorText(err));
    }
  }

  const until = code && new Date(code.expires_at).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });

  return (
    <section className="stack">
      <h2>{household.name}</h2>
      <div className="card">
        <ul className="list">
          {household.members.map((m) => (
            <li key={m.id}>
              <span className="grow">
                {m.name} {m.id === me.id && <span className="muted small">(я)</span>}
              </span>
              <span className="muted small">{m.login}</span>
              {m.is_admin && <span className="badge">админ</span>}
              {m.telegram_linked && <span className="badge">Telegram</span>}
            </li>
          ))}
        </ul>
      </div>

      <div className="card stack">
        <h3>Telegram</h3>
        {me.telegram_linked ? (
          <div className="row between">
            <span>Бот привязан.</span>
            <button className="link" onClick={() => void unlink()}>
              Отвязать
            </button>
          </div>
        ) : code ? (
          <p>
            Отправь боту <code>/link {code.code}</code>. Код действует до {until}.
          </p>
        ) : (
          <button className="primary" onClick={() => void getCode()}>
            Получить код для бота
          </button>
        )}
      </div>

      {me.is_admin && (
        <form className="card stack" onSubmit={addMember}>
          <h3>Добавить члена семьи</h3>
          <p className="muted small">У каждого свой логин: свой день вносит сам, дни других может только смотреть.</p>
          <input placeholder="Имя" value={name} onChange={(e) => setName(e.target.value)} required />
          <input placeholder="Логин (латиница)" value={login} onChange={(e) => setLogin(e.target.value)} required />
          <input
            placeholder="Пароль, от 8 символов"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            minLength={8}
            required
          />
          <label className="row">
            <input type="checkbox" checked={isAdmin} onChange={(e) => setIsAdmin(e.target.checked)} />
            Может добавлять людей
          </label>
          <button className="primary">Добавить</button>
        </form>
      )}
      {msg && <div className="note">{msg}</div>}
    </section>
  );
}
