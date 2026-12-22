import { useState, type FormEvent } from "react";
import { api } from "../api";
import { useI18n } from "../i18n";
import LangPicker from "../LangPicker";
import ThemePicker from "../ThemePicker";
import { errorText } from "../useAsync";

const guessTz = () => Intl.DateTimeFormat().resolvedOptions().timeZone || "Europe/Berlin";

export default function Login({ onToken }: { onToken: (t: string) => void }) {
  const { t, lang, setLang } = useI18n();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [household, setHousehold] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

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
      </form>
    </div>
  );
}
