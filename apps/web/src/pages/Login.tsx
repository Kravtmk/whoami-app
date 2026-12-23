import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useI18n } from "../i18n";
import LangPicker from "../LangPicker";
import { inTelegram } from "../telegram";
import ThemePicker from "../ThemePicker";
import { ResetByCode } from "./PasswordForms";
import { errorText } from "../useAsync";

const guessTz = () => Intl.DateTimeFormat().resolvedOptions().timeZone || "Europe/Berlin";

interface Props {
  onToken: (t: string) => void;
  /** почему не получилось войти по Telegram; пусто, если Telegram просто не привязан */
  problem?: string;
}

export default function Login({ onToken, problem }: Props) {
  const { t, lang, setLang } = useI18n();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [forgot, setForgot] = useState(false);
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [household, setHousehold] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [canRegister, setCanRegister] = useState(false);

  // Новые семьи обычно закрыты. Не узнали — кнопку просто не показываем
  useEffect(() => {
    api.registration().then((r) => setCanRegister(r.open), () => {});
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res =
        mode === "login"
          ? await api.login(login, password)
          : await api.register({ household_name: household, name, login, password, timezone: guessTz(), language: lang });
      onToken(res.access_token);
    } catch (err) {
      setError(errorText(t, err));
    } finally {
      setBusy(false);
    }
  }

  if (forgot)
    return (
      <div className="center">
        <div className="card auth stack">
          <div className="row between">
            <h1>{t.password.title}</h1>
            <LangPicker onPick={setLang} />
          </div>
          <ResetByCode onToken={onToken} onBack={() => setForgot(false)} />
        </div>
      </div>
    );

  return (
    <div className="center">
      <form className="card auth" onSubmit={submit}>
        <div className="row between">
          <h1 className="brand">
            <span className="logo" aria-hidden="true" />
            {t.appName}
          </h1>
          <div className="row">
            <LangPicker onPick={setLang} />
            <ThemePicker />
          </div>
        </div>
        <p className="muted">{t.tagline}</p>
        {inTelegram && (problem ? <div className="error">{problem}</div> : <p className="note">{t.login.telegramHint}</p>)}
        {mode === "register" && (
          <>
            <label>
              {t.login.household}
              <input value={household} onChange={(e) => setHousehold(e.target.value)} required />
            </label>
            <label>
              {t.login.name}
              <input value={name} onChange={(e) => setName(e.target.value)} required />
            </label>
          </>
        )}
        <label>
          {t.login.login}
          <input value={login} onChange={(e) => setLogin(e.target.value)} autoComplete="username" required />
        </label>
        <label>
          {t.login.password}
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            minLength={mode === "register" ? 8 : undefined}
            required
          />
        </label>
        {error && <div className="error">{error}</div>}
        <button className="primary" disabled={busy}>
          {mode === "login" ? t.login.signIn : t.login.create}
        </button>
        {mode === "login" && (
          <button type="button" className="link" onClick={() => setForgot(true)}>
            {t.login.forgot}
          </button>
        )}
        {canRegister && (
          <button
            type="button"
            className="link"
            onClick={() => {
              setMode(mode === "login" ? "register" : "login");
              setError("");
            }}
          >
            {mode === "login" ? t.login.toRegister : t.login.toLogin}
          </button>
        )}
      </form>
    </div>
  );
}
