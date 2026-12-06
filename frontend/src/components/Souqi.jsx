import { useEffect, useId, useRef, useState } from "react";
import { usePrefs } from "../preferences.jsx";
import { SOUQI_IDLE_MS, souqiScrollStep } from "../souqiMotion.mjs";
import "../styles/souqi.css";

let greetedThisPageLoad = false;
function SouqiArt() {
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
    <g className="souqi-arm">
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
    <path className="souqi-eye" d="M30 36q4-7 8 0"
      fill="none" stroke="#9de0ff" strokeWidth="2.7" strokeLinecap="round"/>
    <path d="M48 36q4-7 8 0m-17 6q4 4 8 0"
      fill="none" stroke="#9de0ff" strokeWidth="2.7" strokeLinecap="round"/>
    <path d="M30 44h3m20 0h3" stroke="#67afff" strokeWidth="2" strokeLinecap="round"/>
  </svg>;
}

export default function Souqi() {
  const { t } = usePrefs();
  const [stage, setStage] = useState("waiting");
  const [manual, setManual] = useState(false);
  const [fast, setFast] = useState(false);
  const [resting, setResting] = useState(true);
  const [hovered, setHovered] = useState(false);
  const [keyboard, setKeyboard] = useState(false);
  const stageRef = useRef("waiting");
  const trigger = useRef(null);
  const panel = useRef(null);
  const widget = useRef(null);
  const cancelIntro = useRef(null);
  const bubble = useId();
  const announce = stage === "hello";
  const open = announce || stage === "hello-out" || manual || (stage === "dock" && (hovered || keyboard));
  const top = announce || stage === "hello-out";
  const concealed = stage === "waiting" || stage === "dock-out" || stage === "hello-out" || (fast && !manual && !keyboard);

  useEffect(() => {
    const mascot = widget.current;
    const preference = window.matchMedia("(prefers-reduced-motion: reduce)");
    const canHover = window.matchMedia("(hover: hover)");
    const header = document.querySelector(".topbar");
    let phaseTimer = 0, settleTimer = 0, layoutFrame = 0;
    let hiddenForScroll = false;
    let sample = {y: Math.max(0, window.scrollY), time: performance.now()};
    const startY = sample.y;

    function change(next) {
      stageRef.current = next;
      setStage(next);
    }
    function after(delay, action) {
      window.clearTimeout(phaseTimer);
      phaseTimer = window.setTimeout(action, delay);
    }
    function remember() {
      greetedThisPageLoad = true;
      try { window.sessionStorage.setItem("souqi-greeting-v2", "1"); } catch {}
    }
    function seen() {
      try { return greetedThisPageLoad || window.sessionStorage.getItem("souqi-greeting-v2") === "1"; }
      catch { return greetedThisPageLoad; }
    }
    function finishGreeting(soft = false) {
      if (stageRef.current === "dock") return;
      window.clearTimeout(phaseTimer);
      remember();
      if (soft && !preference.matches && stageRef.current !== "waiting") {
        change(stageRef.current.startsWith("hello") ? "hello-out" : "dock-out");
        after(240, () => change("dock"));
      } else change("dock");
    }
    cancelIntro.current = finishGreeting;

    function finishHello() {
      if (mascot.contains(document.activeElement) || (canHover.matches && mascot.matches(":hover"))) {
        after(150, finishHello);
        return;
      }
      change("hello-out");
      after(240, () => change("dock"));
    }
    function playGreeting() {
      if (document.hidden || preference.matches || window.scrollY > 12) return finishGreeting();
      remember();
      change("intro-dock");
      after(450, () => {
        change("dock-out");
        after(240, () => {
          change("hello");
          after(3000, finishHello);
        });
      });
    }

    function place() {
      layoutFrame = 0;
      if (header) mascot.style.setProperty("--souqi-header-end", Math.ceil(header.getBoundingClientRect().bottom) + "px");
    }
    function queue() {
      if (!layoutFrame) layoutFrame = window.requestAnimationFrame(place);
    }
    function onScroll() {
      const next = {y: Math.max(0, window.scrollY), time: performance.now()};
      const step = souqiScrollStep(sample, next);
      if (!step.moved) return;
      sample = next;
      if (stageRef.current !== "dock" && (step.fast || Math.abs(next.y - startY) >= 12) && !stageRef.current.endsWith("-out")) finishGreeting(true);
      if (preference.matches) { queue(); return; }
      setResting(false);
      if (step.fast && !hiddenForScroll) {
        hiddenForScroll = true;
        setFast(true);
        setHovered(false);
      }
      window.clearTimeout(settleTimer);
      settleTimer = window.setTimeout(() => {
        hiddenForScroll = false;
        setFast(false);
        setResting(true);
      }, SOUQI_IDLE_MS);
    }
    function onPreference() {
      if (!preference.matches) return;
      window.clearTimeout(settleTimer);
      hiddenForScroll = false;
      setFast(false);
      setResting(true);
      finishGreeting();
      queue();
    }
    function onVisibility() {
      if (document.hidden) finishGreeting();
      else {
        window.clearTimeout(settleTimer);
        hiddenForScroll = false;
        setFast(false);
        setResting(true);
        queue();
      }
    }

    const observer = new ResizeObserver(queue);
    observer.observe(document.body);
    if (header) observer.observe(header);
    window.addEventListener("scroll", onScroll, { passive:true });
    window.addEventListener("resize", queue);
    preference.addEventListener("change", onPreference);
    document.addEventListener("visibilitychange", onVisibility);
    queue();
    if (seen() || preference.matches || startY > 12 || document.hidden) change("dock");
    else after(520, playGreeting);
    return () => {
      cancelIntro.current = null;
      observer.disconnect();
      window.clearTimeout(phaseTimer);
      window.clearTimeout(settleTimer);
      window.cancelAnimationFrame(layoutFrame);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", queue);
      preference.removeEventListener("change", onPreference);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  useEffect(() => {
    if (!manual) return;
    function outside(event) {
      if (!widget.current?.contains(event.target)) setManual(false);
    }
    document.addEventListener("pointerdown", outside);
    document.addEventListener("focusin", outside);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("focusin", outside);
    };
  }, [manual]);

  useEffect(() => {
    if (!hovered || stage !== "dock") return;
    function escapeHover(event) {
      if (event.key === "Escape" && !event.defaultPrevented && !widget.current?.contains(document.activeElement)) {
        setHovered(false);
        setManual(false);
      }
    }
    document.addEventListener("keydown", escapeHover);
    return () => document.removeEventListener("keydown", escapeHover);
  }, [hovered, stage]);

  function dismiss() {
    cancelIntro.current?.();
    if (widget.current?.contains(document.activeElement)) trigger.current?.focus({ preventScroll:true });
    setManual(false);
    setHovered(false);
    setKeyboard(false);
  }

  return <div className="souqi-viewport">
    <aside ref={widget} className="souqi" data-stage={stage} data-top={top ? "" : undefined}
      data-concealed={concealed ? "" : undefined} data-resting={resting && !open ? "" : undefined}
      aria-hidden={concealed || undefined} inert={concealed ? "" : undefined}
      aria-label={t("Souqi, shopping assistant", "سوقي، مساعد التسوق")}
      onPointerEnter={event => { if (event.pointerType === "mouse") setHovered(true); }}
      onPointerLeave={() => setHovered(false)}
      onFocus={event => { if (event.target.matches(":focus-visible")) setKeyboard(true); }}
      onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setKeyboard(false); }}
      onKeyDown={event => { if (event.key === "Escape" && open) { event.stopPropagation(); dismiss(); } }}>
      <button type="button" ref={trigger} className="souqi-trigger" tabIndex={concealed ? -1 : 0}
        aria-expanded={open} aria-controls={bubble} aria-label={t("Souqi", "سوقي")}
        onClick={() => {
          if (announce) { panel.current?.querySelector(".souqi-chat")?.focus(); return; }
          cancelIntro.current?.();
          setManual(value => !value);
        }}>
        <SouqiArt />
      </button>
      <section ref={panel} id={bubble} className="souqi-bubble" hidden={!open} aria-label={t("Welcome from Souqi", "ترحيب من سوقي")}>
        <button className="souqi-close" type="button" onClick={dismiss} aria-label={t("Close welcome", "اقفل الترحيب")}>
          <svg aria-hidden="true" width="15" height="15" viewBox="0 0 16 16">
            <path d="m4 4 8 8m0-8-8 8" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
          </svg>
        </button>
        <p>{t("Hi, I’m Souqi 👋 Want to find something together?", "هاي، أنا سوقي 👋 تحب ندوّر على حاجة سوا؟")}</p>
        <a className="souqi-chat" href="#/chat?focus=1">{t("Open chat", "افتح الشات")}</a>
      </section>
    </aside>
  </div>;
}
