import { useState, type FormEvent } from "react";
import { api, ApiError } from "../api";
import ThemePicker from "../ThemePicker";

const guessTz = () => Intl.DateTimeFormat().resolvedOptions().timeZone || "Europe/Berlin";

export default function Login({ onToken }: { onToken: (t: string) => void }) {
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
          : await api.register({ household_name: household, name, login, password, timezone: guessTz() });
      onToken(res.access_token);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Нет связи с сервером");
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
            Кто Я
          </h1>
          <ThemePicker />
        </div>
        <p className="muted">На что уходит твоё время по ролям. Без оценок.</p>
        {mode === "register" && (
          <>
            <label>
              Название семьи
              <input value={household} onChange={(e) => setHousehold(e.target.value)} required />
            </label>
            <label>
              Твоё имя
              <input value={name} onChange={(e) => setName(e.target.value)} required />
            </label>
          </>
        )}
        <label>
          Логин
          <input value={login} onChange={(e) => setLogin(e.target.value)} autoComplete="username" required />
        </label>
        <label>
          Пароль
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
          {mode === "login" ? "Войти" : "Создать семью"}
        </button>
        <button
          type="button"
          className="link"
          onClick={() => {
            setMode(mode === "login" ? "register" : "login");
            setError("");
          }}
        >
          {mode === "login" ? "Новая семья? Регистрация" : "Уже есть аккаунт? Войти"}
        </button>
      </form>
    </div>
  );
}
