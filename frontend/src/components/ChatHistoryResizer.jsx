import { useEffect, useRef, useState } from "react";
import { usePrefs } from "../preferences.jsx";
import "../styles/chat-history-resize.css";

const storageKey = "souqsmart:chat-history-width";
const minWidth = 216;
const defaultWidth = 276;
const limit = value => Math.max(minWidth, Math.min(560, value));

export function useHistoryWidth(shell) {
  const [preferred, setPreferred] = useState(() => {
    try {
      const value = Number(localStorage.getItem(storageKey));
      return Number.isFinite(value) && value >= minWidth ? limit(value) : defaultWidth;
    } catch { return defaultWidth; }
  });
  const [shellWidth, setShellWidth] = useState(0);
  useEffect(() => {
    const node = shell.current;
    if (!node) return;
    const measure = () => setShellWidth(node.clientWidth);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(node);
    return () => observer.disconnect();
  }, [shell]);
  const max = shellWidth ? limit(shellWidth - 345) : 560;
  const width = Math.min(max, preferred);
  function resize(value, finished = false) {
    const updated = Math.min(max, limit(Math.round(value)));
    setPreferred(updated);
    if (finished) {
      try { localStorage.setItem(storageKey, String(updated)); } catch { /* optional storage */ }
    }
  }
  return {width, max, resize};
}

export default function ChatHistoryResizer({width, max, resize}) {
  const { t, ar, nf } = usePrefs();
  const drag = useRef(null);
  const sign = ar ? -1 : 1;
  const label = t("Resize chat history", "غيّر عرض سجل المحادثات");
  const sizeFrom = event => drag.current.width + (event.clientX - drag.current.x) * sign;
  function end(event) {
    if (drag.current?.id !== event.pointerId) return;
    const widthOnEnd = event.type === "pointerup" ? sizeFrom(event) : width;
    drag.current = null;
    resize(widthOnEnd, true);
  }
  return <div className="chat-history-resizer" role="separator" tabIndex={0}
    aria-label={label} title={label} aria-orientation="vertical" aria-controls="souqsmart-history"
    aria-valuemin={minWidth} aria-valuemax={max} aria-valuenow={width}
    aria-valuetext={t(nf(width) + " pixels", nf(width) + " بكسل")}
    onPointerDown={event => {
      if (event.button !== 0 || drag.current) return;
      event.preventDefault();
      event.currentTarget.focus({preventScroll:true});
      event.currentTarget.setPointerCapture(event.pointerId);
      drag.current = {id:event.pointerId, x:event.clientX, width};
    }}
    onPointerMove={event => { if (drag.current?.id === event.pointerId) resize(sizeFrom(event)); }}
    onPointerUp={end} onPointerCancel={end} onLostPointerCapture={end}
    onKeyDown={event => {
      const step = event.shiftKey ? 48 : 16;
      const next = {ArrowRight:width+sign*step, ArrowLeft:width-sign*step, Home:minWidth, End:max}[event.key];
      if (next === undefined) return;
      event.preventDefault();
      resize(next, true);
    }}>
    <span aria-hidden="true" />
  </div>;
}
