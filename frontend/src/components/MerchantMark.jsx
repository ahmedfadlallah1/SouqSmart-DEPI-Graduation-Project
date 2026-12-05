import { useState } from "react";
import { merchantBrand } from "./merchantMark.mjs";
import "../styles/merchant-mark.css";

function Mark({ src, wordmark, tone, compact, automatic }) {
  const [broken, setBroken] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const showAsset = Boolean(src) && !broken;
  if (automatic && broken) return null;
  const classes = [
    "merchant-mark",
    compact && "merchant-mark--compact",
    (showAsset || wordmark) && "merchant-mark--logo",
    showAsset && tone === "dark" && "merchant-mark--dark",
    automatic && !loaded && "merchant-mark--pending",
  ].filter(Boolean).join(" ");
  return <span className={classes} aria-hidden="true">
    {showAsset ? <img src={src} referrerPolicy="no-referrer" alt="" onLoad={() => setLoaded(true)} onError={() => setBroken(true)} />
      : wordmark ? <b className="merchant-wordmark" dir="ltr">{wordmark}</b> : <svg viewBox="0 0 24 24" focusable="false" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round">
        <path d="M4 10v10h16V10M3 10l2-5h14l2 5H3Zm7 10v-6h4v6" />
      </svg>}
  </span>;
}

export default function MerchantMark({ store, href, compact = false }) {
  const brand = merchantBrand(store, href);
  const automatic = !brand && typeof store === "string" && store.trim()
    ? (import.meta.env.VITE_API_URL || "") + "/api/v1/merchant-logo?store=" + encodeURIComponent(store.slice(0, 110))
    : null;
  const src = brand?.asset ? import.meta.env.BASE_URL + "merchant-marks/" + brand.asset : automatic;
  return <Mark key={src ?? brand?.wordmark ?? "unknown"} src={src} wordmark={brand?.wordmark} tone={brand?.tone} compact={compact} automatic={Boolean(automatic)} />;
}
