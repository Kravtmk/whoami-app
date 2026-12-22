import { useState, type FormEvent } from "react";
import { api } from "../api";
import { LANG_NAMES, LANGS, useI18n, type Lang } from "../i18n";
import type { Household, LinkCode, User } from "../types";
import { errorText } from "../useAsync";

interface Props {
  me: User;
  household: Household;
  onChanged: () => Promise<void>;
}

export default function Family({ me, household, onChanged }: Props) {
  const { t, lang } = useI18n();
  const [name, setName] = useState("");
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [isAdmin, setIsAdmin] = useState(false);
  const [language, setLanguage] = useState<Lang>(lang);
  const [msg, setMsg] = useState("");
  const [code, setCode] = useState<LinkCode | null>(null);

  async function addMember(e: FormEvent) {
    e.preventDefault();
    setMsg("");
    try {
      await api.addMember({ name, login, password, is_admin: isAdmin, timezone: me.timezone, language });
      setName("");
      setLogin("");
      setPassword("");
      setIsAdmin(false);
      setMsg(t.family.done(login.toLowerCase()));
      await onChanged();
    } catch (err) {
      setMsg(errorText(t, err));
    }
  }

  async function getCode() {
    setMsg("");
    try {
      setCode(await api.linkCode());
    } catch (err) {
      setMsg(errorText(t, err));
    }
  }

  async function unlink() {
    try {
      await api.unlinkTelegram();
      setCode(null);
      await onChanged();
    } catch (err) {
      setMsg(errorText(t, err));
    }
  }

  const until = code && new Date(code.expires_at).toLocaleTimeString(t.locale, { hour: "2-digit", minute: "2-digit" });

  return (
    <section className="stack">
      <h2>{household.name}</h2>
      <div className="card">
        <ul className="list">
          {household.members.map((m) => (
            <li key={m.id}>
              <span className="grow">
                {m.name} {m.id === me.id && <span className="muted small">({t.me})</span>}
              </span>
              <span className="muted small">{m.login}</span>
              {m.is_admin && <span className="badge">{t.family.admin}</span>}
              {m.telegram_linked && <span className="badge">Telegram</span>}
            </li>
          ))}
        </ul>
      </div>

      <div className="card stack">
        <h3>Telegram</h3>
        {me.telegram_linked ? (
          <div className="row between">
            <span>{t.family.botLinked}</span>
            <button className="link" onClick={() => void unlink()}>
              {t.family.unlink}
            </button>
          </div>
        ) : code ? (
          <p>
            {t.family.sendToBot} <code>/link {code.code}</code>. {t.family.codeUntil(until ?? "")}
          </p>
        ) : (
          <button className="primary" onClick={() => void getCode()}>
            {t.family.getCode}
          </button>
        )}
      </div>

      {me.is_admin && (
        <form className="card stack" onSubmit={addMember}>
          <h3>{t.family.addMember}</h3>
          <p className="muted small">{t.family.aboutMembers}</p>
          <input placeholder={t.family.name} value={name} onChange={(e) => setName(e.target.value)} required />
          <input placeholder={t.family.login} value={login} onChange={(e) => setLogin(e.target.value)} required />
          <input
            placeholder={t.family.password}
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            minLength={8}
            required
          />
          <select value={language} onChange={(e) => setLanguage(e.target.value as Lang)} aria-label={t.family.language}>
            {LANGS.map((l) => (
              <option key={l} value={l}>
                {LANG_NAMES[l]}
              </option>
            ))}
          </select>
          <label className="row">
            <input type="checkbox" checked={isAdmin} onChange={(e) => setIsAdmin(e.target.checked)} />
            {t.family.canAdd}
          </label>
          <button className="primary">{t.add}</button>
        </form>
      )}
      {msg && <div className="note">{msg}</div>}
    </section>
  );
}
