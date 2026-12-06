import { useEffect, useId, useRef, useState } from "react";
import { usePrefs } from "../preferences.jsx";
import Icon from "./Icon.jsx";
import { boundView, clamp, containSize, gestureCenter, gestureDistance, hoverLens, zoomAt } from "./galleryGeometry.mjs";
import "../styles/product-gallery.css";

const neutral = {scale: 1, x: 0, y: 0};

function source(entry) {
  const value = entry?.largeSrc;
  return typeof value === "string" && value.trim() ? value : null;
}

function pixelWidth(entry) {
  return Number(entry?.width) || 0;
}

function pixelHeight(entry) {
  return Number(entry?.height) || 0;
}

export default function ProductGallery({ product, media = [] }) {
  const { t, ar, nf } = usePrefs();
  const titleId = useId();
  const valid = media.filter(entry => entry?.src);
  const [index, setIndex] = useState(0);
  const [open, setOpen] = useState(false);
  const [view, setView] = useState(neutral);
  const [lens, setLens] = useState(null);
  const [failedLarge, setFailedLarge] = useState(null);
  const [failedPreview, setFailedPreview] = useState(null);
  const dialog = useRef(null);
  const trigger = useRef(null);
  const preview = useRef(null);
  const frame = useRef(null);
  const closeButton = useRef(null);
  const closeTouch = useRef(null);
  const pointerMap = useRef(new Map());
  const gesture = useRef(null);
  const current = valid[index] || valid[0];
  const largeSource = source(current);
  const displaySource = largeSource && failedLarge !== largeSource ? largeSource : current?.src;
  const zoomable = Boolean(displaySource);
  const mediaSize = () => ({
    width: preview.current?.naturalWidth || pixelWidth(current) || 1,
    height: preview.current?.naturalHeight || pixelHeight(current) || 1,
  });
  const latestView = useRef(view);

  useEffect(() => {
    if (!open) return;
    const node = dialog.current;
    if (!node?.open) node?.showModal();
    const previously = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeButton.current?.focus();
    return () => {
      if (node?.open) node.close();
      document.body.style.overflow = previously;
      trigger.current?.focus();
    };
  }, [open]);

  function changeView(next) {
    const bounds = frame.current?.getBoundingClientRect();
    latestView.current = bounds?.width && bounds.height ? boundView(next, bounds, mediaSize()) : next;
    setView(latestView.current);
  }

  function changeImage(next) {
    if (!valid.length) return;
    setIndex((next + valid.length) % valid.length);
    setLens(null);
    setFailedLarge(null);
    pointerMap.current.clear();
    gesture.current = null;
    changeView(neutral);
  }

  function maxScale() {
    const r = frame.current?.getBoundingClientRect();
    if (!zoomable || !r?.width || !r.height) return 1;
    const dimensions = mediaSize();
    const contained = containSize(r.width, r.height, dimensions.width, dimensions.height);
    const nativeWidth = displaySource === largeSource ? pixelWidth(current) : dimensions.width;
    return clamp(nativeWidth / contained.width, 2, 4);
  }

  function zoomButton(delta) {
    const base = latestView.current;
    const next = clamp(base.scale + delta, 1, maxScale());
    changeView(zoomAt(base, next, {x: 0, y: 0}));
  }

  function inspect(event) {
    if (event.pointerType === "touch" || !preview.current?.naturalWidth) return;
    const button = event.currentTarget;
    const rect = button.getBoundingClientRect();
    const dimensions = mediaSize();
    if (displaySource === largeSource && pixelWidth(current) && pixelHeight(current)) {
      dimensions.width = pixelWidth(current);
      dimensions.height = pixelHeight(current);
    }
    setLens(hoverLens({width: button.clientWidth, height: button.clientHeight}, dimensions,
      {x: event.clientX - rect.left - button.clientLeft, y: event.clientY - rect.top - button.clientTop}));
  }

  function point(event) {
    return {x: event.clientX, y: event.clientY};
  }

  function startPointer(event) {
    if (event.button !== 0 || pointerMap.current.size >= 2) return;
    event.currentTarget.setPointerCapture?.(event.pointerId);
    pointerMap.current.set(event.pointerId, point(event));
    const values = [...pointerMap.current.values()];
    if (values.length === 2) {
      const start = gestureCenter(...values);
      const r = event.currentTarget.getBoundingClientRect();
      gesture.current = {start, distance: gestureDistance(...values),
        pinch: true, view: latestView.current,
        anchor: {x: start.x - r.left - r.width / 2, y: start.y - r.top - r.height / 2}};
    } else {
      gesture.current = {start: values[0], view: latestView.current, pinch: false, swipe: event.pointerType === "touch"};
    }
  }

  function movePointer(event) {
    const active = pointerMap.current;
    if (!active.has(event.pointerId) || !gesture.current) return;
    active.set(event.pointerId, point(event));
    const g = gesture.current;
    if (active.size === 2 && g.pinch && g.distance > 0 && zoomable) {
      const values = [...active.values()];
      const center = gestureCenter(...values);
      const target = clamp(g.view.scale * gestureDistance(...values) / g.distance, 1, maxScale());
      changeView(zoomAt(g.view, target, g.anchor, {x: center.x - g.start.x, y: center.y - g.start.y}));
    } else if (active.size === 1 && !g.pinch && g.view.scale > 1) {
      changeView({...g.view, x: g.view.x + event.clientX - g.start.x, y: g.view.y + event.clientY - g.start.y});
    }
  }

  function endPointer(event, canceled = false) {
    const active = pointerMap.current;
    if (!active.has(event.pointerId)) return;
    active.delete(event.pointerId);
    const [remaining] = [...active.values()];
    const g = gesture.current;
    if (remaining) {
      gesture.current = {start: remaining, view: latestView.current, pinch: false, swipe: false};
      return;
    }
    gesture.current = null;
    if (canceled || !g?.swipe || g.pinch || g.view.scale > 1 || valid.length < 2) return;
    const dx = event.clientX - g.start.x;
    const dy = event.clientY - g.start.y;
    if (Math.abs(dx) > 36 && Math.abs(dx) > Math.abs(dy) * 1.25)
      changeImage(index + ((dx < 0) !== ar ? 1 : -1));
  }

  function dismiss() {
    setOpen(false);
    changeView(neutral);
    pointerMap.current.clear();
    gesture.current = null;
  }

  function closeTapStart(event) {
    if (event.pointerType === "touch") closeTouch.current = {id: event.pointerId, ...point(event)};
  }

  function closeTapEnd(event) {
    const start = closeTouch.current;
    closeTouch.current = null;
    // A previous swipe can suppress Chrome's synthetic click; a short tap on the
    // explicit close control can still dismiss it. Keyboard and mouse use click.
    if (event.pointerType === "touch" && start?.id === event.pointerId
        && gestureDistance(start, point(event)) < 12) dismiss();
  }

  function keys(event) {
    if (event.key === "Escape") return;
    if (valid.length < 2 || !["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    changeImage(index + ((event.key === "ArrowRight") !== ar ? 1 : -1));
  }

  if (!current || failedPreview === current.src) {
    const icon = {phones: "phone", laptops: "laptop", headphones: "headphones"}[product.category] || "logo";
    return <div className="gallery-empty" aria-label={t("Product images", "صور المنتج")}>
      <Icon name={icon} size={58} />
      {current?.retailer && <a href={current.sourceUrl} target="_blank" rel="noreferrer">{t("View product photo at the retailer", "شوف صورة المنتج عند المتجر")}</a>}
      <p>{t("No approved image available for this version", "مفيش صورة معتمدة للنسخة دي")}</p>
    </div>;
  }

  const pictureLabel = (ar ? current.altAr : null) || current.alt || product.name;
  const attribution = current.sourceUrl?.startsWith("https://") ? current.sourceUrl : null;
  const license = current.licenseUrl?.startsWith("https://") ? current.licenseUrl : null;
  const modelNote = (ar ? current.modelNoteAr : null) || current.modelNote;
  const creditChanges = (ar ? current.changesAr : null) || current.changes;

  return <section className="product-gallery" aria-label={t("Product images", "صور المنتج")}>
    <figure className="gallery-figure">
      <button type="button" className="gallery-main-image" ref={trigger}
        onPointerEnter={inspect} onPointerMove={inspect} onPointerLeave={() => setLens(null)}
        aria-label={t("Open product image viewer","افتح صورة المنتج بملء الشاشة")}
        onClick={() => {setLens(null); setOpen(true);}}>
        <img ref={preview} src={current.src} alt={pictureLabel} className="gallery-preview" fetchPriority="high"
          decoding="async" draggable="false" referrerPolicy="no-referrer"
          onError={() => {setFailedPreview(current.src); setLens(null);}} />
        <span className="gallery-expand" aria-hidden="true">
          <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65">
            <path d="M15 3h6v6M9 21H3v-6M21 3l-6 6M3 21l6-6"/>
          </svg>
        </span>
        {lens && <span className="gallery-lens" aria-hidden="true"
          style={{width: lens.size, height: lens.size, left: lens.x, top: lens.y}}>
          <img src={displaySource} alt="" referrerPolicy="no-referrer"
            onError={() => {
              if (displaySource === largeSource) setFailedLarge(largeSource);
              else setLens(null);
            }}
            style={{width: lens.imageWidth, height: lens.imageHeight, left: -lens.bgX, top: -lens.bgY}} />
        </span>}
      </button>
      {(current.illustrative || attribution || modelNote) && <figcaption>
        {current.illustrative && <span>{t("Illustrative image", "صورة توضيحية")}</span>}
        {modelNote && <span>{modelNote}</span>}
        {attribution && <a href={attribution} target="_blank" rel="noreferrer">
          {current.sourceName || t("Image source","مصدر الصورة")}</a>}
        {current.license && (license ? <a href={license} target="_blank" rel="noreferrer"><bdi>{current.license}</bdi></a> : <span><bdi>{current.license}</bdi></span>)}
        {creditChanges && <span>{creditChanges}</span>}
      </figcaption>}
    </figure>
    {valid.length > 1 && <div className="gallery-thumbs" aria-label={t("Product images", "صور المنتج")}>
      {valid.map((entry, n) => <button type="button" key={entry.src} aria-pressed={index === n}
        aria-label={t("View image " + nf(n + 1), "عرض الصورة " + nf(n + 1))}
        onClick={() => changeImage(n)}>
        <img src={entry.src} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer" draggable="false" />
      </button>)}
    </div>}
    {open && <dialog className="gallery-dialog" ref={dialog} aria-labelledby={titleId}
      onCancel={(event) => {event.preventDefault(); dismiss();}}
      onKeyDown={keys}
      onClick={(event) => {if (event.target === event.currentTarget) dismiss();}}>
      <section className="gallery-dialog-content">
        <header className="gallery-dialog-header">
          <div className="gallery-dialog-title"><div id={titleId}><bdi>{pictureLabel}</bdi>{current.illustrative && <span className="gallery-dialog-note"> · {t("Illustrative image", "صورة توضيحية")}</span>}</div>
            {modelNote && <p className="gallery-dialog-note">{modelNote}</p>}</div>
          <button type="button" ref={closeButton} className="gallery-dialog-close" onClick={dismiss}
            onPointerDown={closeTapStart} onPointerUp={closeTapEnd} onPointerCancel={() => {closeTouch.current = null;}}>{t("Close", "إغلاق")} <span aria-hidden="true">×</span></button>
        </header>
        <div className="gallery-dialog-frame" ref={frame} onPointerDown={startPointer} onPointerMove={movePointer}
          onPointerUp={endPointer} onPointerCancel={(event) => endPointer(event, true)}>
          <img src={displaySource}
            alt={pictureLabel} draggable="false" referrerPolicy="no-referrer"
            className="gallery-dialog-photo"
            onError={() => {
              if (source(current) && failedLarge !== source(current)) setFailedLarge(source(current));
              else { dismiss(); setFailedPreview(current.src); }
            }}
            style={{transform: `translate(${view.x}px, ${view.y}px) scale(${view.scale})`}} />
        </div>
        {(valid.length > 1 || zoomable) && <footer className="gallery-dialog-tools">
          {valid.length > 1 && <>
            <button type="button" onClick={() => changeImage(index - 1)}>{t("Previous", "السابقة")}</button>
            <span aria-live="polite">{nf(index + 1)} / {nf(valid.length)}</span>
            <button type="button" onClick={() => changeImage(index + 1)}>{t("Next", "التالية")}</button>
          </>}
          {zoomable && <>
            <button type="button" aria-label={t("Zoom out", "تصغير")} onClick={() => zoomButton(-0.5)}>−</button>
            <button type="button" aria-label={t("Zoom in", "تكبير")} onClick={() => zoomButton(0.5)}>+</button>
          </>}
        </footer>}
      </section>
    </dialog>}
  </section>;
}
