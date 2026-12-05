import { useState } from "react";
import { merchantBrand } from "./merchantMark.mjs";
import "../styles/merchant-mark.css";

function Mark({ asset, wordmark, tone, compact }) {
  const [broken, setBroken] = useState(false);
  const showAsset = Boolean(asset) && !broken;
  const classes = [
    "merchant-mark",
    compact && "merchant-mark--compact",
    (showAsset || wordmark) && "merchant-mark--logo",
    showAsset && tone === "dark" && "merchant-mark--dark",
  ].filter(Boolean).join(" ");
  return <span className={classes} aria-hidden="true">
    {showAsset ? <img src={import.meta.env.BASE_URL + "merchant-marks/" + asset} alt="" onError={() => setBroken(true)} />
      : wordmark ? <b className="merchant-wordmark" dir="ltr">{wordmark}</b> : <svg viewBox="0 0 24 24" focusable="false" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round">
        <path d="M4 10v10h16V10M3 10l2-5h14l2 5H3Zm7 10v-6h4v6" />
      </svg>}
  </span>;
}

export default function MerchantMark({ store, href, compact = false }) {
  const brand = merchantBrand(store, href);
  return <Mark key={brand?.asset ?? brand?.wordmark ?? "unknown"} asset={brand?.asset} wordmark={brand?.wordmark} tone={brand?.tone} compact={compact} />;
}
