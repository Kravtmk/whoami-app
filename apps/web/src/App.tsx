import { useCallback, useEffect, useState } from "react";
import { api, setUnauthorizedHandler, token } from "./api";
import Login from "./pages/Login";
import Today from "./pages/Today";
import WheelPage from "./pages/WheelPage";
import Profile from "./pages/Profile";
import Roles from "./pages/Roles";
import Tests from "./pages/Tests";
import Family from "./pages/Family";
import LangPicker from "./LangPicker";
import ThemePicker from "./ThemePicker";
import { useI18n, type Lang } from "./i18n";
import type { Household, User } from "./types";
import { errorText } from "./useAsync";

const TABS = ["day", "wheel", "profile", "roles", "tests", "family"] as const;
type Tab = (typeof TABS)[number];
// на этих вкладках можно смотреть другого члена семьи
const WITH_MEMBER: Tab[] = ["day", "wheel", "profile"];

export default function App() {
  const { t, setLang } = useI18n();
  const [error, setError] = useState("");
  const [me, setMe] = useState<User | null>(null);
  const [household, setHousehold] = useState<Household | null>(null);
  const [loading, setLoading] = useState(Boolean(token.get()));
  const [tab, setTab] = useState<Tab>("day");
  // чей день, колесо и профиль смотрим: свои можно менять, чужие только читать
  const [viewId, setViewId] = useState<number | null>(null);

  const logout = useCallback(() => {
    token.clear();
    setMe(null);
    setHousehold(null);
    setViewId(null);
  }, []);

  const load = useCallback(async () => {
    try {
      const [u, h] = await Promise.all([api.me(), api.household()]);
      setLang(u.language);
      setMe(u);
      setHousehold(h);
    } catch {
      logout();
    } finally {
      setLoading(false);
    }
  }, [logout, setLang]);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    if (token.get()) void load();
  }, [load, logout]);

  if (loading) return <div className="center muted">{t.loading}</div>;
  if (!me || !household)
    return (
      <Login
        onToken={(value) => {
          token.set(value);
          setLoading(true);
          void load();
        }}
      />
    );

  // сначала сервер: после смены языка экраны заново берут у него тексты тестов
  async function pickLang(l: Lang) {
    try {
      setMe(await api.setLanguage(l));
      setLang(l);
      setError("");
    } catch (e) {
      setError(errorText(t, e));
    }
  }

  const viewed = household.members.find((m) => m.id === viewId) ?? me;
  const readOnly = viewed.id !== me.id;
  const userParam = readOnly ? viewed.id : undefined;

  return (
    <div className="app">
      <header className="top">
        <div className="brand">
          <span className="logo" aria-hidden="true" />
          {t.appName}
        </div>
        {household.members.length > 1 && WITH_MEMBER.includes(tab) && (
          <select
            className="who"
            value={viewed.id}
            onChange={(e) => setViewId(Number(e.target.value))}
            aria-label={t.whose}
          >
            {household.members.map((m) => (
              <option key={m.id} value={m.id}>
                {m.id === me.id ? `${m.name} (${t.me})` : m.name}
              </option>
            ))}
          </select>
        )}
        <LangPicker onPick={(l) => void pickLang(l)} />
        <ThemePicker />
        <button className="link" onClick={logout}>
          {t.signOut}
        </button>
      </header>
      <nav className="tabs">
        {TABS.map((id) => (
          <button key={id} className={id === tab ? "tab active" : "tab"} onClick={() => setTab(id)}>
            {t.tabs[id]}
          </button>
        ))}
      </nav>
      {error && <div className="error">{error}</div>}
      <main>
        {tab === "day" && <Today key={viewed.id} userId={userParam} readOnly={readOnly} who={viewed.name} />}
        {tab === "wheel" && <WheelPage key={viewed.id} userId={userParam} />}
        {tab === "profile" && (
          <Profile key={viewed.id} userId={userParam} onOpenTests={() => setTab("tests")} />
        )}
        {tab === "roles" && <Roles />}
        {tab === "tests" && <Tests />}
        {tab === "family" && <Family me={me} household={household} onChanged={load} />}
      </main>
    </div>
  );
}
