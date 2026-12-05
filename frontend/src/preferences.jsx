import { createContext, useContext, useEffect, useMemo, useState } from "react";

const Prefs = createContext(null);
const names = {
  phones: ["Phones", "موبايلات"], laptops: ["Laptops", "لابتوبات"], headphones: ["Headphones", "سماعات"],
  Brand: ["Brand", "العلامة التجارية"], Processor: ["Processor", "المعالج"], RAM: ["RAM", "الرام"],
  Storage: ["Storage", "التخزين"], Screen: ["Screen", "الشاشة"], Camera: ["Camera", "الكاميرا"],
  "Main camera": ["Main camera", "الكاميرا الرئيسية"], Battery: ["Battery", "البطارية"],
  "Battery life": ["Battery life", "مدة البطارية"], "Noise cancelling": ["Noise cancelling", "عزل الضوضاء"],
  "Price (EGP)": ["Price (EGP)", "السعر (جنيه)"], GB: ["GB", "جيجابايت"], MP: ["MP", "ميجابكسل"],
  inches: ["in", "بوصة"], hours: ["hours", "ساعة"], Yes: ["Yes", "نعم"], No: ["No", "لا"],
  online: ["Online", "يعمل"], configured: ["Configured", "الإعدادات موجودة"],
  missing: ["Not configured", "غير مُعدّ"], available: ["Connected", "متصل"],
  unavailable: ["Unavailable", "غير متاح"], disabled: ["Disabled", "غير مفعّل"],
  connected: ["Connected", "متصل"], checkFailed: ["Check failed", "فشل فحص الاتصال"],
};

const errors = [
  [/response was interrupted/i, "The response was interrupted. Reopen the chat to check whether it was saved.", "الرد اتقطع. افتح المحادثة تاني عشان تتأكد إذا كانت الإجابة اتحفظت."],
  [/wrong admin password/i, "Wrong admin password.", "كلمة مرور المسؤول غير صحيحة."],
  [/cannot reach|network|could not load/i, "Could not reach the service. Try again.", "تعذر الاتصال بالخدمة. حاول تاني."],
  [/session expired|session is invalid/i, "Your session expired. Please sign in again.", "جلسة الدخول انتهت. سجّل الدخول من جديد."],
  [/please sign in/i, "Please sign in first.", "سجّل الدخول الأول."],
  [/groq_api_key|ai service is not configured/i, "AI is not configured on the server.", "خدمة الذكاء الاصطناعي مش متضبطة على الخادم."],
  [/google login is not configured/i, "Google sign-in is not configured.", "تسجيل الدخول بجوجل مش متضبط."],
  [/google|credential/i, "Google sign-in failed. Try again.", "تعذر تسجيل الدخول بجوجل. حاول تاني."],
  [/empty/i, "Enter a message first.", "اكتب رسالة الأول."],
];

export function useStored(key, fallback, kind = "localStorage") {
  const [value, setValue] = useState(() => {
    try { return JSON.parse(window[kind].getItem(key)) ?? fallback; } catch { return fallback; }
  });
  useEffect(() => {
    try { window[kind].setItem(key, JSON.stringify(value)); } catch { /* storage is optional */ }
  }, [key, kind, value]);
  return [value, setValue];
}

export function Preferences({ children }) {
  const [storedLanguage, setLanguage] = useStored("souqsmart:language", "ar");
  const [storedTheme, setTheme] = useStored("souqsmart:theme", "light");
  const language = storedLanguage === "en" ? "en" : "ar";
  const theme = storedTheme === "dark" ? "dark" : "light";
  useEffect(() => {
    const html = document.documentElement;
    html.lang = language;
    html.dir = language === "ar" ? "rtl" : "ltr";
    html.dataset.theme = theme;
  }, [language, theme]);
  const value = useMemo(() => {
    const ar = language === "ar";
    const locale = ar ? "ar-EG" : "en-GB";
    const t = (en, arabic) => ar ? arabic : en;
    const nf = (n, opts = {}) => n == null || !Number.isFinite(Number(n)) ? "—" : Intl.NumberFormat(locale, opts).format(n);
    const price = n => nf(n, { style:"currency", currency:"EGP", maximumFractionDigits:2, minimumFractionDigits:0 });
    const date = (raw, withTime = false) => {
      if (!raw) return "—";
      const value = String(raw);
      // SQLite logs are UTC but do not include a timezone marker.
      const parsed = new Date(/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(?:\.\d+)?$/.test(value) ? value.replace(" ", "T")+"Z" : value);
      return Number.isNaN(+parsed) ? "—" : new Intl.DateTimeFormat(locale,
        withTime ? { dateStyle:"medium", timeStyle:"short", timeZone:"UTC" } : { dateStyle:"medium", timeZone:"UTC" }).format(parsed);
    };
    const label = key => names[key] ? t(...names[key]) : key;
    const specLabel = key => {
      if (names[key]) return label(key);
      const match = key.match(/^(.+) \((.+)\)$/);
      return match ? label(match[1]) + " (" + label(match[2]) + ")" : key;
    };
    const issue = (problem) => {
      const message = typeof problem === "string" ? problem : problem?.message;
      const known = errors.find(([pattern]) => pattern.test(message ?? ""));
      return known ? t(known[1], known[2]) : t("Something went wrong. Try again.", "حصل خطأ. حاول تاني.");
    };
    return { language, theme, ar, t, label, specLabel, nf, price, date, issue, setLanguage, setTheme };
  }, [language, theme, setLanguage, setTheme]);
  return <Prefs.Provider value={value}>{children}</Prefs.Provider>;
}

export function usePrefs() { return useContext(Prefs); }
