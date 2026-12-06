import { createContext, useContext, useEffect, useState } from "react";
import { fetchOfferLinks, recordOfferClick } from "../api.js";
import { usePrefs } from "../preferences.jsx";
import { hasObservedOfferTimeout, modelSearchHref, safeOfferHref } from "../offerNavigation.mjs";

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

export default function StoreOfferLink({ productId, offerId = "catalog", url, model, variant,
  placement = "catalog", compact = false, track = true, className }) {
  const links = useContext(StoreLinks) || fallbackLinks;
  const { t } = usePrefs();
  const [opened, setOpened] = useState(null);
  if (!safeOfferHref(url)) return null;
  let choice = track ? links.get(keyFor(productId, offerId)) : null;
  if (track && !choice && !Number.isSafeInteger(productId)) {
    // Older chat history didn't save IDs. Only a unique current URL may backfill them.
    const known = [...links.values()].filter(row => row.canonical_url === url);
    if (known.length === 1) choice = known[0];
  }
  // A historical chat link shouldn't change to another product if the offer is replaced later.
  const current = choice?.canonical_url === url ? choice : null;
  const href = safeOfferHref(current?.href) ? current.href : url;
  const searchHref = modelSearchHref(model, variant);
  const timeoutObserved = hasObservedOfferTimeout(url);
  function record(event) {
    if ((event.type === "click" && event.button !== 0) || (event.type === "auxclick" && event.button !== 1)) return;
    setOpened(url);
    if (!track) return;
    const trackedProduct = current?.product_id ?? productId;
    if (!Number.isSafeInteger(trackedProduct) || trackedProduct <= 0 || !globalThis.crypto?.randomUUID) return;
    // No blocking navigation, no second listener for keyboard clicks, no retries.
    recordOfferClick({ event_id: crypto.randomUUID(), product_id: trackedProduct, offer_id: current?.offer_id ?? offerId, placement }).catch(() => {});
  }
  const searchLink = searchHref && <a className="store-offer-alternate" href={searchHref} target="_blank" rel="noopener noreferrer">
    {t("Search for this model elsewhere", "دور على نفس الموديل في متاجر تانية")}</a>;
  return <span className="store-offer-outbound">
    {timeoutObserved && <span className="store-offer-alert" role="status">
      {t("The retailer didn’t respond on our last check. The price is historical and availability is unconfirmed.",
        "المتجر ما ردّش وقت آخر فحص. السعر مسجّل من قبل والتوفر مش مؤكد.")}</span>}
    {timeoutObserved && searchLink}
    <a className={timeoutObserved ? "store-offer-retry" : (className || (compact ? "store-offer-link" : "button-link secondary store-offer-link"))} href={href}
      target="_blank" rel={current?.affiliate ? "noopener noreferrer sponsored" : "noopener noreferrer"}
      onClick={record} onAuxClick={record}>{timeoutObserved
      ? t("Try the original retailer link", "جرّب رابط المتجر الأصلي")
      : t("View offer at store", "شوف العرض عند المتجر")}</a>
    {current?.affiliate && <small className="store-offer-disclosure">{t("We may earn a commission if you buy through this link.",
      "قد نحصل على عمولة عند الشراء من هذا الرابط")}</small>}
    <details className="store-offer-recovery" key={url}>
      <summary>{opened === url ? t("Store tab not loading?", "صفحة المتجر مش بتفتح؟") :
        t("Link not loading?", "الرابط مش بيفتح؟")}</summary>
      <span>{t("If the store shows a blank page or an error, close its tab and continue here.",
        "لو صفحة المتجر بيضا أو فيها خطأ، اقفل التبويب وكمّل من هنا.")}</span>
      {!timeoutObserved && searchLink}
      {searchHref && <span>{t("Search results are not verified offers. Check the variant, price and stock before buying.",
        "نتايج البحث مش عروض متحقّق منها. اتأكد من النسخة والسعر والتوفر قبل الشراء.")}</span>}
    </details>
  </span>;
}
