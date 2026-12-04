import { usePrefs } from "../preferences.jsx";

function localNote(note, ar) {
  if (!note) return null;
  const [en, localized] = note.split(" | ");
  return ar ? localized || en : en;
}

export default function CatalogEvidence({ product }) {
  const { t, ar, date } = usePrefs();
  const source = (url, label) => url?.startsWith("https://")
    ? <a href={url} target="_blank" rel="noopener noreferrer">{label}</a> : null;
  const checked = value => value && <span className="small">{t("Checked","اتراجع في")}: <bdi>{date(value)}</bdi></span>;
  const spec = product.spec_status || (product.spec_url ? "family_only" : "unverified");
  const offer = product.price_status || (product.price_url && product.price_egp != null ? "verified" : "unverified");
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
    <li>
      <strong>{t("Price and availability","السعر والتوفّر")}</strong>
      <span>{offer==="verified" ? t("Verified store offer","عرض متجر موثّق") :
        offer==="out_of_stock" ? t("Out of stock at the checked store","غير متاح في المتجر اللي اتراجع") :
        t("No verified price","مفيش سعر متحقق")}</span>
      {product.price_store && <bdi>{product.price_store}</bdi>}
      {localNote(product.price_note, ar) && <span className="small" dir="auto">{localNote(product.price_note, ar)}</span>}
      {source(product.price_url,t("Open seller listing","افتح صفحة البيع"))}
      {checked(product.price_checked_on || (product.price_url && product.verified_on))}
    </li>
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
