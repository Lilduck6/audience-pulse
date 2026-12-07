/** French and English. */
import { createInstance, type i18n } from "i18next";
import { initReactI18next } from "react-i18next";

import en from "./en.json";
import fr from "./fr.json";

export const LANGUAGE_KEY = "pulse.lang";
export const LANGUAGES = ["fr", "en"] as const;
export type Language = (typeof LANGUAGES)[number];

/** Narrow any string to a language we have. */
const asLanguage = (value: string | null | undefined): Language | undefined =>
  LANGUAGES.find((language) => language === value);

/** The user's stored choice, else the first browser preference we speak, else English. */
export function detectLanguage(stored: string | null, browser: readonly string[]): Language {
  const preferred = browser.map((tag) => asLanguage(tag.toLowerCase().split("-")[0]));
  return asLanguage(stored) ?? preferred.find(Boolean) ?? "en";
}

/** Build the translator. The page's language follows it, and a later change is remembered. */
export function createI18n(language: Language): i18n {
  const instance = createInstance();
  void instance.use(initReactI18next).init({
    lng: language,
    fallbackLng: "en",
    resources: { en: { translation: en }, fr: { translation: fr } },
    interpolation: { escapeValue: false },
    initAsync: false,
  });
  document.documentElement.lang = language;
  // Registered after init, so that only a real change is stored.
  instance.on("languageChanged", (next) => {
    document.documentElement.lang = next;
    localStorage.setItem(LANGUAGE_KEY, next);
  });
  return instance;
}
