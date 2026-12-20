import { useCallback, useEffect, useState } from "react";
import { api, setUnauthorizedHandler, token } from "./api";
import Login from "./pages/Login";
import Today from "./pages/Today";
import WheelPage from "./pages/WheelPage";
import Roles from "./pages/Roles";
import Family from "./pages/Family";
import ThemePicker from "./ThemePicker";
import type { Household, User } from "./types";

type Tab = "day" | "wheel" | "roles" | "family";
const TABS: { id: Tab; label: string }[] = [
  { id: "day", label: "День" },
  { id: "wheel", label: "Колесо" },
  { id: "roles", label: "Роли" },
  { id: "family", label: "Семья" },
];

export default function App() {
  const [me, setMe] = useState<User | null>(null);
  const [household, setHousehold] = useState<Household | null>(null);
  const [loading, setLoading] = useState(Boolean(token.get()));
  const [tab, setTab] = useState<Tab>("day");
  // чей день и колесо смотрим: свои можно менять, чужие только читать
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
      setMe(u);
      setHousehold(h);
    } catch {
      logout();
    } finally {
      setLoading(false);
    }
  }, [logout]);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    if (token.get()) void load();
  }, [load, logout]);

  if (loading) return <div className="center muted">Загрузка…</div>;
  if (!me || !household)
    return (
      <Login
        onToken={(t) => {
          token.set(t);
          setLoading(true);
          void load();
        }}
      />
    );

  const viewed = household.members.find((m) => m.id === viewId) ?? me;
  const readOnly = viewed.id !== me.id;
  const userParam = readOnly ? viewed.id : undefined;

  return (
    <div className="app">
      <header className="top">
        <div className="brand">
          <span className="logo" aria-hidden="true" />
          Кто Я
        </div>
        {household.members.length > 1 && (tab === "day" || tab === "wheel") && (
          <select
            className="who"
            value={viewed.id}
            onChange={(e) => setViewId(Number(e.target.value))}
            aria-label="Чьи данные"
          >
            {household.members.map((m) => (
              <option key={m.id} value={m.id}>
                {m.id === me.id ? `${m.name} (я)` : m.name}
              </option>
            ))}
          </select>
        )}
        <ThemePicker />
        <button className="link" onClick={logout}>
          Выйти
        </button>
      </header>
      <nav className="tabs">
        {TABS.map((t) => (
          <button key={t.id} className={t.id === tab ? "tab active" : "tab"} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </nav>
      <main>
        {tab === "day" && <Today key={viewed.id} userId={userParam} readOnly={readOnly} who={viewed.name} />}
        {tab === "wheel" && <WheelPage key={viewed.id} userId={userParam} />}
        {tab === "roles" && <Roles />}
        {tab === "family" && <Family me={me} household={household} onChanged={load} />}
      </main>
    </div>
  );
}
