import { useEffect, useRef, useState } from "react";
import { ADSENSE_STATUS_ATTRIBUTE, adVisibility, catalogAdsenseConfig } from "../catalogAdConfig.mjs";
import { usePrefs } from "../preferences.jsx";
import "../styles/catalog-ad.css";

const config = catalogAdsenseConfig(import.meta.env);
const scriptId = "souqsmart-adsense-js";
const requested = new WeakSet();
let scriptInFlight;

function loadAdsense(client) {
  if (scriptInFlight) return scriptInFlight;
  scriptInFlight = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.id = scriptId;
    script.async = true;
    script.crossOrigin = "anonymous";
    script.src = `https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=${client}`;
    const timer = window.setTimeout(() => {
      script.remove();
      reject(new Error("Ad script did not load"));
    }, 8000);
    script.onload = () => { window.clearTimeout(timer); resolve(); };
    script.onerror = () => {
      window.clearTimeout(timer);
      script.remove();
      reject(new Error("Ad script unavailable"));
    };
    document.head.appendChild(script);
  });
  return scriptInFlight;
}

export function hasCatalogAdvertisement() {
  return Boolean(config);
}

export default function CatalogAdvertisement() {
  const { t } = usePrefs();
  const slot = useRef(null);
  const [status, setStatus] = useState("pending");

  useEffect(() => {
    if (!config || !slot.current) return;
    const element = slot.current;
    let alive = true;
    let timer;
    const update = () => {
      const next = adVisibility(element.getAttribute(ADSENSE_STATUS_ATTRIBUTE));
      if (alive && next !== "pending") {
        window.clearTimeout(timer);
        setStatus(next);
      }
    };
    const observer = new MutationObserver(update);
    observer.observe(element, { attributes: true, attributeFilter: [ADSENSE_STATUS_ATTRIBUTE] });
    update();

    loadAdsense(config.client).then(() => {
      if (!alive || !element.isConnected || requested.has(element)) return;
      if (!element.getBoundingClientRect().width) return setStatus("hidden");
      requested.add(element);
      timer = window.setTimeout(() => { if (alive) setStatus("hidden"); }, 12000);
      (window.adsbygoogle ||= []).push({});
    }).catch(() => {
      if (alive) setStatus("hidden");
    });

    return () => {
      alive = false;
      window.clearTimeout(timer);
      observer.disconnect();
    };
  }, []);

  if (!config || status === "hidden") return null;
  return (
    <aside className="catalog-ad" data-ad-visibility={status}>
      {status === "filled" && <p className="catalog-ad-label">{t("Advertisements", "إعلان")}</p>}
      <ins ref={slot} className="adsbygoogle" style={{display:"block"}}
        data-ad-client={config.client} data-ad-slot={config.slot} data-ad-format="auto"
        data-full-width-responsive="true" />
    </aside>
  );
}
