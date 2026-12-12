// All UI text goes through translation keys. English is the source;
// bg.json carries the same keys in Bulgarian (P7-05; i18n.test.ts keeps them in step).
import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import bg from "./bg.json";
import en from "./en.json";

export const LANGS = ["en", "bg"] as const;
export type AppLang = (typeof LANGS)[number];
const KEY = "sct.lang";

function stored(): AppLang {
  try {
    const v = localStorage.getItem(KEY);
    return v === "bg" ? "bg" : "en";
  } catch {
    return "en";
  }
}

export function setLanguage(lang: AppLang): Promise<unknown> {
  try { localStorage.setItem(KEY, lang); } catch { /* private mode: keep for this session */ }
  document.documentElement.lang = lang;
  return i18n.changeLanguage(lang);
}

void i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, bg: { translation: bg } },
  lng: stored(),
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});
if (typeof document !== "undefined") document.documentElement.lang = i18n.language;

export default i18n;
