// Сайт внутри Telegram (Mini App). В обычном браузере ничего отсюда не работает и не загружается.

import type { Lang } from "./i18n";

interface WebApp {
  initData: string;
  ready: () => void;
  expand: () => void;
  isVersionAtLeast: (version: string) => boolean;
  setHeaderColor: (color: string) => void;
  setBackgroundColor: (color: string) => void;
  checkHomeScreenStatus: (callback: (status: string) => void) => void;
  addToHomeScreen: () => void;
  disableVerticalSwipes: () => void;
  enableVerticalSwipes: () => void;
  showConfirm: (message: string, callback: (ok: boolean) => void) => void;
}

const SDK = "https://telegram.org/js/telegram-web-app.js?65";

/** Данные запуска Telegram кладёт в адрес после #: на сервер эта часть адреса сама не уходит. */
export function initDataFrom(hash: string): string {
  return new URLSearchParams(hash.replace(/^#/, "")).get("tgWebAppData") ?? "";
}

/** Подписанная строка «кто открыл приложение». Пусто — мы в обычном браузере. */
export const initData = typeof location === "undefined" ? "" : initDataFrom(location.hash);
export const inTelegram = initData !== "";

const webApp = () => (window as { Telegram?: { WebApp?: WebApp } }).Telegram?.WebApp;

/** Язык из Telegram, пока человек не выбрал свой. Для входа не годится: здесь подпись не проверена. */
export function telegramLang(known: readonly Lang[], data = initData): Lang | undefined {
  try {
    const user = JSON.parse(new URLSearchParams(data).get("user") ?? "{}") as { language_code?: string };
    return known.find((l) => l === user.language_code?.split("-")[0]);
  } catch {
    return undefined;
  }
}

/** Скрипт Telegram грузим только внутри Telegram. Не загрузился — сайт всё равно работает. */
export function startTelegram(): void {
  if (!inTelegram) return;
  const script = document.createElement("script");
  script.src = SDK;
  script.onload = () => {
    webApp()?.ready();
    webApp()?.expand();
    paintTelegram();
  };
  document.head.append(script);
}

/** Шапка Telegram под фон темы сайта. */
export function paintTelegram(): void {
  const app = webApp();
  const bg = getComputedStyle(document.documentElement).getPropertyValue("--bg-solid").trim();
  if (!app || !/^#[0-9a-f]{6}$/i.test(bg)) return;
  if (app.isVersionAtLeast("6.9")) app.setHeaderColor(bg);
  if (app.isVersionAtLeast("6.1")) app.setBackgroundColor(bg);
}

/**
 * Можно ли вынести приложение на экран телефона. iPhone всегда отвечает unknown, Android точно знает,
 * стоит ли иконка. Старый Telegram не ответит, тогда кнопку не показываем.
 */
export function onHomeScreenReady(callback: () => void): void {
  const app = webApp();
  if (!inTelegram || !app?.isVersionAtLeast("8.0")) return;
  app.checkHomeScreenStatus((status) => {
    if (status === "unknown" || status === "missed") callback();
  });
}

/** Дальше ведёт сам Telegram. На iPhone он откроет Safari, для этого у бота должен быть Main Mini App. */
export function addToHomeScreen(): void {
  webApp()?.addToHomeScreen();
}

/** Пока двигают снимок, палец вниз не должен сворачивать приложение. */
export function holdSwipes(on: boolean): void {
  const app = webApp();
  if (!inTelegram || !app?.isVersionAtLeast("7.7")) return;
  if (on) app.disableVerticalSwipes();
  else app.enableVerticalSwipes();
}

/** Вопрос «точно?». Обычный confirm в рамке Telegram Web браузер молча запрещает. */
export function ask(message: string): Promise<boolean> {
  const app = webApp();
  if (inTelegram && app?.isVersionAtLeast("6.2")) {
    // длиннее 256 символов Telegram не принимает
    return new Promise((resolve) => app.showConfirm(message.slice(0, 256), resolve));
  }
  return Promise.resolve(window.confirm(message));
}
