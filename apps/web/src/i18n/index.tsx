import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { en, type Dict } from "./en";
import { it } from "./it";
import { ru } from "./ru";
import { telegramLang } from "../telegram";

export type { Dict };
export type Lang = "en" | "ru" | "it";

export const DICTS: Record<Lang, Dict> = { en, ru, it };
export const LANG_NAMES: Record<Lang, string> = { en: "English", ru: "Русский", it: "Italiano" };
export const LANGS = Object.keys(DICTS) as Lang[];

const KEY = "whoami.lang";

/** Язык этого браузера: нужен до входа. После входа главный — язык аккаунта. */
export function savedLang(): Lang {
  const l = localStorage.getItem(KEY);
  return LANGS.find((x) => x === l) ?? telegramLang(LANGS) ?? "en";
}

interface I18n {
  lang: Lang;
  t: Dict;
  setLang: (l: Lang) => void;
}

const Context = createContext<I18n>({ lang: "en", t: en, setLang: () => {} });

export const useI18n = () => useContext(Context);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setState] = useState<Lang>(savedLang);
  const t = DICTS[lang];

  useEffect(() => {
    document.documentElement.lang = lang;
    document.title = t.appName;
    // под этим именем сайт встанет на домашний экран телефона
    document.querySelector('meta[name="apple-mobile-web-app-title"]')?.setAttribute("content", t.appName);
    document.querySelector('link[rel="manifest"]')?.setAttribute("href", `/manifest-${lang}.json`);
  }, [lang, t]);

  const setLang = useCallback((l: Lang) => {
    localStorage.setItem(KEY, l);
    setState(l);
  }, []);

  return <Context.Provider value={{ lang, t, setLang }}>{children}</Context.Provider>;
}
