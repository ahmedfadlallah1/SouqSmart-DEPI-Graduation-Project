import { useState } from "react";
import { merchantMark } from "./merchantMark.mjs";
import "../styles/merchant-mark.css";

function Mark({ asset, compact }) {
  const [broken, setBroken] = useState(false);
  const showAsset = Boolean(asset) && !broken;
  return <span className={`merchant-mark${compact ? " merchant-mark--compact" : ""}${showAsset ? " merchant-mark--logo" : ""}`} aria-hidden="true">
    {showAsset ? <img src={import.meta.env.BASE_URL + "merchant-marks/" + asset} alt="" onError={() => setBroken(true)} />
      : <svg viewBox="0 0 24 24" focusable="false" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round">
        <path d="M4 10v10h16V10M3 10l2-5h14l2 5H3Zm7 10v-6h4v6" />
      </svg>}
  </span>;
}

export default function MerchantMark({ store, compact = false }) {
  const asset = merchantMark(store);
  return <Mark key={asset ?? "unknown"} asset={asset} compact={compact} />;
}
