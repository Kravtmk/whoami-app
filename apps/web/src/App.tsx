import { useCallback, useEffect, useState } from "react";
import { api, ApiError, setUnauthorizedHandler, token } from "./api";
import Login from "./pages/Login";
import Today from "./pages/Today";
import WheelPage from "./pages/WheelPage";
import Profile from "./pages/Profile";
import Roles from "./pages/Roles";
import Tests from "./pages/Tests";
import Achievements from "./pages/Achievements";
import SheetPage from "./pages/SheetPage";
import Family from "./pages/Family";
import Kids from "./pages/Kids";
import Avatar, { forgetAvatars } from "./Avatar";
import LangPicker from "./LangPicker";
import SyncBar from "./SyncBar";
import ThemePicker from "./ThemePicker";
import { useI18n, type Lang } from "./i18n";
import { forget, refresh, savedSession, saveSession, startSync, sync, unsent } from "./store";
import { ask, initData, inTelegram } from "./telegram";
import type { Household, User } from "./types";
import { errorText } from "./useAsync";

const TABS = ["day", "wheel", "profile", "roles", "tests", "achievements", "family"] as const;
// лист А4 открывается с колеса, своей вкладки у него нет
type Tab = (typeof TABS)[number] | "sheet";
// на этих вкладках можно смотреть другого члена семьи
const WITH_MEMBER: Tab[] = ["day", "wheel", "profile"];

export default function App() {
  const { t, setLang } = useI18n();
  const [error, setError] = useState("");
  // почему не вышло войти
  const [enterError, setEnterError] = useState<unknown>(null);
  // с тем, что сохранено, приложение открывается сразу и без сервера
  const [saved] = useState(savedSession);
  const [me, setMe] = useState<User | null>(saved?.me ?? null);
  const [household, setHousehold] = useState<Household | null>(saved?.household ?? null);
  const [loading, setLoading] = useState(!saved && (inTelegram || Boolean(token.get())));
  const [tab, setTab] = useState<Tab>("day");
  // чей день, колесо и профиль смотрим: свои можно менять, чужие только читать
  const [viewId, setViewId] = useState<number | null>(null);

  // expired — вход истёк сам: неотправленные записи дождутся, пока человек войдёт снова
  const logout = useCallback((expired: boolean) => {
    forget(expired);
    token.clear();
    forgetAvatars();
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
      setEnterError(null);
      saveSession(u, h);
    } catch (e) {
      // 401 уже обработал setUnauthorizedHandler. Нет связи — это не выход: остаёмся с сохранённым,
      // а если его нет, объясняем на странице входа
      if (!(e instanceof ApiError && e.status === 401)) setEnterError(e);
    } finally {
      setLoading(false);
    }
  }, [setLang]);

  useEffect(() => {
    setUnauthorizedHandler(() => logout(true));
    if (token.get()) void load();
    else if (inTelegram) void enter();

    async function enter() {
      try {
        token.set((await api.telegramLogin(initData)).access_token);
      } catch (e) {
        // не привязан — это не ошибка: страница входа сама объяснит, что делать
        if (!(e instanceof ApiError && e.status === 404)) setEnterError(e);
        setLoading(false);
        return;
      }
      await load();
    }
  }, [load, logout]);

  const userId = me?.id;
  useEffect(() => (userId === undefined ? undefined : startSync()), [userId]);
  useEffect(refresh, [tab]);

  // админ мог включить или выключить детский вид, пока приложение лежало в фоне
  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState === "visible" && token.get()) void load();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [load]);

  if (loading) return <div className="center muted">{t.loading}</div>;
  if (!me || !household)
    return (
      <Login
        problem={enterError ? errorText(t, enterError) : ""}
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
      void sync(); // «Сон» на новом языке называется иначе
    } catch (e) {
      setError(errorText(t, e));
    }
  }

  async function signOut() {
    if (unsent() > 0) await sync();
    const left = unsent();
    if (left > 0 && !(await ask(t.sync.confirmSignOut(String(left))))) return;
    logout(false);
  }

  // новую аватарку видно сразу и в шапке, и в «Семье»
  function changeMe(u: User) {
    setMe(u);
    setHousehold((h) => h && { ...h, members: h.members.map((m) => (m.id === u.id ? u : m)) });
  }

  if (me.kids_view)
    return <Kids me={me} problem={error} onPickLang={(l) => void pickLang(l)} onSignOut={() => void signOut()} />;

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
          <div className="who">
            <Avatar person={viewed} />
            <select value={viewed.id} onChange={(e) => setViewId(Number(e.target.value))} aria-label={t.whose}>
              {household.members.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.id === me.id ? `${m.name} (${t.me})` : m.name}
                </option>
              ))}
            </select>
          </div>
        )}
        <LangPicker onPick={(l) => void pickLang(l)} />
        <ThemePicker />
        {/* в Telegram вход происходит сам, выйти — значит отвязать Telegram во вкладке «Семья» */}
        {!inTelegram && (
          <button className="link" onClick={() => void signOut()}>
            {t.signOut}
          </button>
        )}
      </header>
      <nav className="tabs">
        {TABS.map((id) => (
          <button key={id} className={id === (tab === "sheet" ? "wheel" : tab) ? "tab active" : "tab"} onClick={() => setTab(id)}>
            {t.tabs[id]}
          </button>
        ))}
      </nav>
      {error && <div className="error">{error}</div>}
      <SyncBar family={readOnly && WITH_MEMBER.includes(tab)} />
      <main>
        {tab === "day" && <Today key={viewed.id} userId={userParam} readOnly={readOnly} who={viewed.name} />}
        {tab === "wheel" && <WheelPage key={viewed.id} userId={userParam} onOpenSheet={() => setTab("sheet")} />}
        {tab === "sheet" && <SheetPage onBack={() => setTab("wheel")} onOpenRoles={() => setTab("roles")} />}
        {tab === "profile" && (
          <Profile key={viewed.id} person={viewed} userId={userParam} onPerson={changeMe} onOpenTests={() => setTab("tests")} />
        )}
        {tab === "roles" && <Roles />}
        {tab === "tests" && <Tests />}
        {tab === "achievements" && <Achievements />}
        {tab === "family" && <Family me={me} household={household} onChanged={load} />}
      </main>
    </div>
  );
}
