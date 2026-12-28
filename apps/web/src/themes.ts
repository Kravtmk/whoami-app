// Темы оформления: названия в словарях i18n, значения CSS-переменных лежат в styles.css (селектор [data-theme]).

import type { Dict } from "./i18n";
import { paintTelegram } from "./telegram";

export interface Theme {
  id: keyof Dict["themes"];
  /** цвета для превью в переключателе: фон, карточка, акцент */
  swatch: [string, string, string];
}

export const THEMES: Theme[] = [
  { id: "auto", swatch: ["#f4f2fb", "#1b1929", "#6a5ae0"] },
  { id: "lavender", swatch: ["#f4f2fb", "#ffffff", "#6a5ae0"] },
  { id: "midnight", swatch: ["#0b1020", "#141b33", "#5ee6c9"] },
  { id: "graphite", swatch: ["#151515", "#1f1f1f", "#f5a524"] },
  { id: "unicorn", swatch: ["#ffd3ea", "#b57cff", "#ff5fa2"] },
  { id: "samurai", swatch: ["#0e0b0b", "#f3e9dc", "#d7263d"] },
  { id: "christmas", swatch: ["#14493a", "#e5484d", "#f4c95d"] },
];

const KEY = "whoami.theme";

export function savedTheme(): string {
  const t = localStorage.getItem(KEY);
  return THEMES.some((x) => x.id === t) ? (t as string) : "auto";
}

/** Показать тему, не запоминая её как выбор человека. */
export function setTheme(id: string) {
  const html = document.documentElement;
  if (id === "auto") html.removeAttribute("data-theme");
  else html.dataset.theme = id;
  // цвет полосы браузера на телефоне под фон темы
  const bg = getComputedStyle(html).getPropertyValue("--bg-solid").trim();
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", bg || "#1f1d2b");
  paintTelegram();
}

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Применить тему. animate: плавное перетекание вместо резкой вспышки. */
export function applyTheme(id: string, animate = false) {
  localStorage.setItem(KEY, id);
  if (!animate || reducedMotion()) {
    setTheme(id);
    return;
  }
  const doc = document as Document & { startViewTransition?: (cb: () => void) => unknown };
  if (doc.startViewTransition) {
    doc.startViewTransition(() => setTheme(id));
    return;
  }
  const html = document.documentElement;
  html.classList.add("theme-anim");
  setTheme(id);
  window.setTimeout(() => html.classList.remove("theme-anim"), 700);
}
