import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { Languages } from "lucide-react";
import catalog from "./locale-catalog.json";
import { bundled } from "./locale-bundled";
import generated from "./locale-generated.json";
import { api, sessionKindKey } from "./api";

export const languages = [
  ["en", "English"], ["hi", "हिन्दी"], ["hinglish", "Hinglish"],
  ["mr", "मराठी"], ["gu", "ગુજરાતી"], ["ta", "தமிழ்"],
  ["bn", "বাংলা"], ["te", "తెలుగు"], ["kn", "ಕನ್ನಡ"],
  ["ml", "മലയാളം"], ["pa", "ਪੰਜਾਬੀ"], ["od", "ଓଡ଼ିଆ"],
] as const;
export type Locale = typeof languages[number][0];
const known = new Set<string>(catalog.map(text => text.trim().replace(/\s+/g, " ")));
const cache = new Map<string, string>();
const cacheKey = "niveshsetu-translations-v1";
try {
  const saved = JSON.parse(localStorage.getItem(cacheKey) || "{}");
  for (const [id, value] of Object.entries(saved)) {
    if (typeof value === "string") cache.set(id, value);
  }
} catch {}
const pending = new Set<string>();
const failed = new Set<string>();
let active: Locale = "en";
let notify = () => {};
let timer: ReturnType<typeof setTimeout> | undefined;
let running = false;
const storageKey = "niveshsetu-language";
const key = (lang: Locale, text: string) => lang + "|" + text;
const clean = (s: string) => s.trim().replace(/\s+/g, " ");

function schedule(lang: Locale, text: string) {
  const id = key(lang, text);
  if (failed.has(id) || cache.has(id) || pending.has(id)) return;
  pending.add(id);
  if (!timer) timer = setTimeout(() => { timer = undefined; void flush(); }, 120);
}
async function flush() {
  if (running || !pending.size) return;
  running = true;
  const ids = [...pending].filter(x => x.startsWith(active + "|")).slice(0, 20);
  ids.forEach(id => pending.delete(id));
  if (!ids.length) { running = false; return; }
  const lang = active;
  const texts = ids.map(x => x.slice(lang.length + 1));
  try {
    const res = await fetch("/api/language/ui", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language: lang, texts }),
      signal: AbortSignal.timeout(45000),
    });
    const data = await res.json();
    if (!res.ok || !data.available || !Array.isArray(data.texts)) throw Error();
    ids.forEach((id, i) => {
      if (typeof data.texts[i] === "string" && data.texts[i].trim()) cache.set(id, data.texts[i]);
      else failed.add(id);
    });
    try { localStorage.setItem(cacheKey, JSON.stringify(Object.fromEntries(cache))); } catch {}
  } catch { ids.forEach(id => failed.add(id)); }
  finally {
    running = false;
    notify();
    if (pending.size) void flush();
  }
}
export function translate(value: string, lang: Locale = active): string {
  if (lang === "en") return value;
  const text = clean(value);
  if (!known.has(text)) return value;
  const generatedPack = generated as Record<string, Record<string, string>>;
  const translated = bundled[lang]?.[text] || generatedPack[lang]?.[text] || cache.get(key(lang, text));
  if (!translated) { schedule(lang, text); return value; }
  return value.replace(value.trim(), translated);
}
const LocaleContext = createContext<{ language: Locale; setLanguage: (l: Locale) => void; revision: number }>({
  language: "en", setLanguage: () => {}, revision: 0,
});
export const useLocale = () => useContext(LocaleContext);
export function LocaleProvider({ children }: { children: ReactNode }) {
  const [language, set] = useState<Locale>(() => {
    try {
      const saved = localStorage.getItem(storageKey);
      return languages.find(([id]) => id === saved)?.[0] || "en";
    } catch { return "en"; }
  });
  const [revision, bump] = useState(0);
  active = language;
  useEffect(() => {
    notify = () => bump(x => x + 1);
    return () => { notify = () => {}; };
  }, []);
  useEffect(() => { document.documentElement.lang = language === "hinglish" ? "hi-Latn" : language; }, [language]);
  function setLanguage(l: Locale) {
    active = l;
    pending.clear();
    failed.clear();
    set(l);
    try { localStorage.setItem(storageKey, l); } catch {}
    if (localStorage.getItem(sessionKindKey) === "account") {
      void api("profile", { preferred_language: l }, "PATCH").catch(() => {
        // Keep the device preference even when the profile service is unavailable.
      });
    }
  }
  return <LocaleContext.Provider value={{ language, setLanguage, revision }}>{children}</LocaleContext.Provider>;
}
export function Localized({ children }: { children: ReactNode }) {
  const { language } = useLocale();
  return <>{typeof children === "string" ? translate(children, language) : children}</>;
}
export function LanguagePicker() {
  const { language, setLanguage } = useLocale();
  return <label className="languagePicker"><Languages size={17} aria-hidden />
    <select aria-label="Language" value={language} onChange={e => setLanguage(e.target.value as Locale)}>
      {languages.map(([id, label]) => <option value={id} key={id}>{label}</option>)}
    </select>
  </label>;
}
