import { usePrefs } from "../preferences.jsx";
import StoreOfferLink from "./StoreOfferLink.jsx";
import { verifiedPrice } from "../catalogOffer.mjs";
import ProductOffer from "./ProductOffer.jsx";

function localNote(note, ar) {
  if (!note) return null;
  const [en, localized] = note.split(" | ");
  return ar ? localized || en : en;
}

export default function CatalogEvidence({ product, placement = "product_details", hidePrice = false }) {
  const { t, ar, date } = usePrefs();
  const source = (url, label) => url?.startsWith("https://")
    ? <a href={url} target="_blank" rel="noopener noreferrer">{label}</a> : null;
  const checked = value => value && <span className="small">{t("Checked","اتراجع في")}: <bdi>{date(value)}</bdi></span>;
  const spec = product.spec_status || (product.spec_url ? "family_only" : "unverified");
  const review = product.review_status || (product.review_url && product.review_excerpt ? "verified" : "unverified");
  return <ul className="catalog-evidence" aria-label={t("Catalog sources","مصادر الكتالوج")}>
    <li>
      <strong>{t("Specifications","المواصفات")}</strong>
      <span>{spec==="verified" ? t("Variant verified","النسخة موثّقة") :
        spec==="family_only" ? t("Model family only; exact variant not verified","مصدر للسلسلة، النسخة الدقيقة مش متحققة") :
        t("Specifications not verified","المواصفات مش متحققة")}</span>
      {product.spec_variant && <bdi className="small">{product.spec_variant}</bdi>}
      {localNote(product.spec_note, ar) && <span className="small" dir="auto">{localNote(product.spec_note, ar)}</span>}
      {source(product.spec_url,t("Manufacturer source","مصدر الشركة المصنّعة"))}
      {checked(product.spec_checked_on || (product.spec_url && product.verified_on))}
    </li>
    {!hidePrice && <li>
      <strong>{t("Price and availability","السعر والتوفّر")}</strong>
      <ProductOffer product={product} showStoreLink={false} />
      {product.price_store && <span className="small">{t("Seller", "المتجر")}: <bdi>{product.price_store}</bdi></span>}
      {localNote(product.price_note, ar) && <span className="small" dir="auto">{localNote(product.price_note, ar)}</span>}
      {verifiedPrice(product) != null && <StoreOfferLink productId={product.id} url={product.price_url} model={product.name} variant={product.spec_variant} placement={placement} compact />}
      {product.price_checked_on && <span className="small">{t("Last checked", "آخر تحقق")}: <bdi>{date(product.price_checked_on)}</bdi></span>}
    </li>}
    <li>
      <strong>{t("Customer review","رأي عميل")}</strong>
      {review==="verified" && product.review_excerpt
        ? <blockquote dir="auto">{product.review_excerpt}</blockquote>
        : <span>{t("No verified customer review","مفيش مراجعة عميل موثّقة")}</span>}
      {localNote(product.review_note, ar) && <span className="small" dir="auto">{localNote(product.review_note, ar)}</span>}
      {source(product.review_url,t("Read original customer review","اقرأ رأي العميل في المصدر"))}
      {checked(product.review_checked_on || (product.review_url && product.verified_on))}
    </li>
  </ul>;
}
