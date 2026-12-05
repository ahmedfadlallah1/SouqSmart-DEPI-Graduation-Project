import { useCallback, useEffect, useId, useRef, useState } from "react";
import { usePrefs } from "../preferences.jsx";
import "../styles/souqi.css";

function SouqiArt({ arm }) {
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
    <path d="M24 65c-5 3-7 8-6 13" fill="none" stroke="#3f78ec" strokeWidth="8" strokeLinecap="round"/>
    <path d="M33 76v5m18-5v5" stroke="#2e61cf" strokeWidth="8" strokeLinecap="round"/>
    <g ref={arm} className="souqi-arm">
      <path d="M58 66c10-1 16-7 18-18" fill="none" stroke="#2458bd" strokeWidth="9" strokeLinecap="round"/>
      <path d="M59 65c9-1 15-7 17-17" fill="none" stroke="#578eff" strokeWidth="4.5" strokeLinecap="round"/>
      <path d="M69 46l-3-4c-1-2 1-4 3-2l2 2v-8a1.6 1.6 0 0 1 3.2 0v6l.7-8a1.6 1.6 0 0 1 3.2.3l-.3 8 1.5-6a1.5 1.5 0 0 1 2.8 1l-1 6 1-2a1.3 1.3 0 0 1 2.4 1l-1.7 7a7.5 7.5 0 0 1-14.7-1Z"
        fill="#f2f7ff" stroke="#3978ea" strokeWidth="1.5" strokeLinejoin="round"/>
    </g>
    <rect x="27" y="56" width="34" height="23" rx="11" fill={`url(#${id}-shell)`} stroke="#2770e7" strokeWidth="2"/>
    <circle cx="60" cy="66" r="4" fill="#d9e9ff" stroke="#3778e7" strokeWidth="1.6"/>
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
  const [open, setOpen] = useState(false);
  const trigger = useRef(null);
  const widget = useRef(null);
  const arm = useRef(null);
  const animation = useRef(null);
  const bubble = useId();

  const wave = useCallback(() => {
    if (document.hidden || window.matchMedia("(prefers-reduced-motion: reduce)").matches || !arm.current?.animate) return;
    animation.current?.cancel();
    animation.current = arm.current.animate([
      { transform:"rotate(0deg)" },
      { transform:"rotate(-16deg)" },
      { transform:"rotate(11deg)" },
      { transform:"rotate(0deg)" },
    ], { duration:590, easing:"ease-in-out" });
  }, []);
  useEffect(() => () => animation.current?.cancel(), []);
  useEffect(() => {
    if (!open) return;
    function outside(event) {
      if (!widget.current?.contains(event.target)) setOpen(false);
    }
    document.addEventListener("pointerdown", outside);
    document.addEventListener("focusin", outside);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("focusin", outside);
    };
  }, [open]);

  function dismiss() {
    setOpen(false);
    trigger.current?.focus({ preventScroll:true });
  }
  return <aside ref={widget} className="souqi" aria-label={t("Souqi, shopping assistant","سوقي، مساعد التسوق")}
    onKeyDown={event => { if (event.key === "Escape" && open) { event.stopPropagation(); dismiss(); } }}>
    <button type="button" ref={trigger} className="souqi-trigger" aria-expanded={open}
      aria-controls={bubble} aria-label={t("Souqi","سوقي")} onClick={() => { if (!open) wave(); setOpen(value => !value); }}>
      <SouqiArt arm={arm} />
      <span>{t("Meet Souqi","اتعرّف على سوقي")}</span>
    </button>
    <section id={bubble} className="souqi-bubble" hidden={!open} aria-label={t("Welcome from Souqi","ترحيب من سوقي")}>
      <button className="souqi-close" type="button" onClick={dismiss} aria-label={t("Close welcome","إغلاق الترحيب")}>
        <svg aria-hidden="true" width="15" height="15" viewBox="0 0 16 16">
          <path d="m4 4 8 8m0-8-8 8" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
        </svg>
      </button>
      <p>{t("Hi! I’m Souqi, your shopping assistant. Tell me what you need and your budget.",
        "أهلًا! أنا سوقي، مساعدك في التسوّق. قولّي بتدور على إيه وميزانيتك كام.")}</p>
      <a className="souqi-chat" href="#/chat?focus=1">{t("Let’s chat","يلا نتشات")}</a>
    </section>
  </aside>;
}
