import { useEffect, useId, useRef, useState } from "react";
import { usePrefs } from "../preferences.jsx";
import "../styles/souqi.css";

const welcomeKey = "souqsmart:souqi-welcomed:v1";
let welcomedWithoutStorage = false;
function isFirstVisit() {
  try { return !window.sessionStorage.getItem(welcomeKey); }
  catch { return !welcomedWithoutStorage; }
}
function rememberVisit() {
  welcomedWithoutStorage = true;
  try { window.sessionStorage.setItem(welcomeKey, "1"); }
  catch { /* Storage can be blocked; the in-memory flag still works during navigation. */ }
}

function SouqiArt({ wave }) {
  const id = useId();
  return <svg className="souqi-art" viewBox="0 0 88 90" focusable="false" aria-hidden="true">
    <defs>
      <linearGradient id={id + "-shell"} x2="0" y2="1" gradientUnits="objectBoundingBox">
        <stop stopColor="#fff"/><stop offset="1" stopColor="#cfe2ff"/>
      </linearGradient>
      <linearGradient id={id + "-glass"} x2="1" y2="1" gradientUnits="objectBoundingBox">
        <stop stopColor="#183764"/><stop offset="1" stopColor="#0d1b35"/>
      </linearGradient>
    </defs>
    <ellipse cx="44" cy="84" rx="27" ry="4" fill="#172d59" opacity=".16"/>
    <path d="M24 65c-5 3-7 8-6 13" fill="none" stroke="#3f78ec" strokeWidth="8" strokeLinecap="round"/>
    <path d="M33 76v5m18-5v5" stroke="#2e61cf" strokeWidth="8" strokeLinecap="round"/>
    <g className={wave ? "souqi-wave" : undefined}>
      <path d="M58 65c9-1 15-7 17-16" fill="none" stroke="#3874e7" strokeWidth="8" strokeLinecap="round"/>
      <path d="M70 46v-5m5 4v-8m5 10 2-6m-11 6c0 4 3 6 6 6 4 0 7-3 7-7"
        fill="none" stroke="#dfedff" strokeWidth="3.3" strokeLinecap="round"/>
      <path d="M64 37l-3-2m20-4 2-3" stroke="#5f97ff" strokeWidth="1.6" strokeLinecap="round"/>
    </g>
    <rect x="27" y="56" width="34" height="23" rx="11" fill={`url(#${id}-shell)`} stroke="#2770e7" strokeWidth="2"/>
    <path d="M37 68h4l3-4 3 4h4" fill="none" stroke="#2970e3" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
    <path d="M43 19v-7" stroke="#3478e7" strokeWidth="3" strokeLinecap="round"/>
    <circle cx="43" cy="9" r="4" fill="#52b5ff" stroke="#2b6bda" strokeWidth="1.6"/>
    <rect x="14" y="28" width="9" height="20" rx="4" fill="#3978e9"/>
    <rect x="64" y="28" width="9" height="20" rx="4" fill="#3978e9"/>
    <rect x="17" y="17" width="52" height="42" rx="15" fill={`url(#${id}-shell)`} stroke="#2b6de0" strokeWidth="2"/>
    <rect x="23" y="23" width="40" height="30" rx="10" fill={`url(#${id}-glass)`}/>
    <path d="M30 36q4-7 8 0m10 0q4-7 8 0m-17 6q4 4 8 0"
      fill="none" stroke="#9de0ff" strokeWidth="2.7" strokeLinecap="round"/>
    <path d="M30 44h3m20 0h3" stroke="#67afff" strokeWidth="2" strokeLinecap="round"/>
  </svg>;
}

export default function Souqi() {
  const { t } = usePrefs();
  const [firstVisit] = useState(isFirstVisit);
  const [open, setOpen] = useState(firstVisit);
  const [manual, setManual] = useState(false);
  const trigger = useRef(null);
  const widget = useRef(null);
  const bubble = useId();
  useEffect(() => { if (firstVisit) rememberVisit(); }, [firstVisit]);

  // The automatic welcome yields to shopping on narrow screens. A manually
  // opened bubble stays open until the shopper dismisses it.
  useEffect(() => {
    if (!open || manual) return;
    const products = document.querySelector(".home-product-grid");
    const onScroll = () => {
      if (window.matchMedia("(max-width: 640px)").matches &&
          (products || document.querySelector(".home-product-grid"))?.getBoundingClientRect().top < window.innerHeight * 0.86 &&
          !widget.current?.contains(document.activeElement)) setOpen(false);
    };
    window.addEventListener("scroll", onScroll, { passive:true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [open, manual]);

  function dismiss() {
    setOpen(false);
    trigger.current?.focus({ preventScroll:true });
  }
  function toggle() {
    setManual(true);
    setOpen(value => !value);
  }
  return <aside ref={widget} className="souqi" aria-label={t("Souqi, shopping assistant","سوقي، مساعد التسوق")}
    onKeyDown={event => { if (event.key === "Escape" && open) { event.stopPropagation(); dismiss(); } }}>
    <button type="button" ref={trigger} className="souqi-trigger" aria-expanded={open}
      aria-controls={bubble} aria-label={t("Souqi","سوقي")} onClick={toggle}>
      <SouqiArt wave={firstVisit} /><span>{t("Souqi","سوقي")}</span>
    </button>
    <section id={bubble} className="souqi-bubble" hidden={!open} aria-label={t("Welcome from Souqi","ترحيب من سوقي")}>
      <button className="souqi-close" type="button" onClick={dismiss} aria-label={t("Close welcome","إغلاق الترحيب")}>
        <svg aria-hidden="true" width="15" height="15" viewBox="0 0 16 16">
          <path d="m4 4 8 8m0-8-8 8" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
        </svg>
      </button>
      <p>{t("Hi 👋 I’m Souqi, your shopping assistant. What’s your budget?",
        "أهلًا 👋 أنا سوقي، مساعدك في التسوّق. بتدوّر على جهاز في حدود كام؟")}</p>
      <a className="souqi-chat" href="#/chat?focus=1">{t("Let’s chat","يلا نتشات")}</a>
    </section>
  </aside>;
}
