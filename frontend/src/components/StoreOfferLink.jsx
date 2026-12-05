import { createContext, useContext, useEffect, useState } from "react";
import { fetchOfferLinks, recordOfferClick } from "../api.js";
import { usePrefs } from "../preferences.jsx";

const StoreLinks = createContext(null);
const fallbackLinks = new Map();
const keyFor = (productId, offerId) => productId + ":" + offerId;

export function StoreLinksProvider({ children }) {
  const [links, setLinks] = useState(fallbackLinks);
  useEffect(() => {
    const controller = new AbortController();
    fetchOfferLinks(controller.signal).then(rows => {
      if (Array.isArray(rows)) setLinks(new Map(rows.map(row => [keyFor(row.product_id, row.offer_id), row])));
    }).catch(() => {}); // Ordinary destination always remains usable.
    return () => controller.abort();
  }, []);
  return <StoreLinks.Provider value={links}>{children}</StoreLinks.Provider>;
}

function isSafeHref(raw) {
  if (typeof raw !== "string" || !raw.startsWith("https://") || /[\s\\]/.test(raw)) return false;
  try {
    const url = new URL(raw);
    return !!url.hostname && !url.username && !url.password && (!url.port || url.port === "443");
  } catch { return false; }
}

export default function StoreOfferLink({ productId, offerId = "catalog", url, placement = "catalog", compact = false }) {
  const links = useContext(StoreLinks) || fallbackLinks;
  const { t } = usePrefs();
  if (!isSafeHref(url)) return null;
  let choice = links.get(keyFor(productId, offerId));
  if (!choice && !Number.isSafeInteger(productId)) {
    // Older chat history didn't save IDs. Only a unique current URL may backfill them.
    const known = [...links.values()].filter(row => row.canonical_url === url);
    if (known.length === 1) choice = known[0];
  }
  // A historical chat link shouldn't change to another product if the offer is replaced later.
  const current = choice?.canonical_url === url ? choice : null;
  const href = isSafeHref(current?.href) ? current.href : url;
  function record(event) {
    if ((event.type === "click" && event.button !== 0) || (event.type === "auxclick" && event.button !== 1)) return;
    const trackedProduct = current?.product_id ?? productId;
    if (!Number.isSafeInteger(trackedProduct) || trackedProduct <= 0 || !globalThis.crypto?.randomUUID) return;
    // No blocking navigation, no second listener for keyboard clicks, no retries.
    recordOfferClick({ event_id: crypto.randomUUID(), product_id: trackedProduct, offer_id: current?.offer_id ?? offerId, placement }).catch(() => {});
  }
  return <span className="store-offer-outbound">
    <a className={compact ? "store-offer-link" : "button-link secondary store-offer-link"} href={href}
      target="_blank" rel={current?.affiliate ? "noopener noreferrer sponsored" : "noopener noreferrer"}
      onClick={record} onAuxClick={record}>{t("View offer at store", "شوف العرض عند المتجر")}</a>
    {current?.affiliate && <small className="store-offer-disclosure">{t("We may earn a commission if you buy through this link.",
      "قد نحصل على عمولة عند الشراء من هذا الرابط")}</small>}
  </span>;
}
