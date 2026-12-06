import { useState } from "react";
import { usePrefs } from "../preferences.jsx";
import { getProductGalleryMedia, getProductIllustration } from "../productGalleryMedia.mjs";
import media from "./productMedia.json";
import "../styles/product-artwork.css";

// A stable database ID is primary. Check the identity before displaying the file.
// Exact-name lookup keeps old comparison snapshots and intentionally re-seeded catalogs working.
const byExactName = new Map(Object.values(media).map(item => [item.name,item]));
export function mediaForProduct(product) {
  const match = media[product.id];
  const entry = match?.name===product.name ? match : byExactName.get(product.name);
  if (!entry || (product.brand && entry.brand!==product.brand) || (product.category && entry.category!==product.category)) return null;
  return entry;
}

export default function ProductArtwork({ product, compact = false }) {
  const { t,label } = usePrefs();
  const item = mediaForProduct(product);
  const category = product.category ?? item?.category;
  const resolved = {...product, category, brand: product.brand ?? item?.brand};
  const gallery = getProductGalleryMedia(resolved)[0];
  const [failed,setFailed] = useState(null);
  const image = failed === gallery.src ? getProductIllustration(resolved) : gallery;
  const newPreview = image.largeSrc ? image : null;
  return <figure className={"product-art"+(compact?" product-art-compact":"")} data-category={category}
    data-image-kind={image.illustrative ? "illustration" : "photo"} data-stage={image.categoryFallback ? "fallback" : item?.stage} data-model={product.name}>
    <div className="product-art-frame">
      <img src={image.src} loading="lazy" decoding="async"
        width={image.previewWidth ?? image.width} height={image.previewHeight ?? image.height}
        alt={t(image.alt || product.name, image.altAr || product.name)}
        onError={image.categoryFallback ? undefined : () => setFailed(image.src)} />
      {!compact && category && <span className="category-tag">{label(category)}</span>}
    </div>
    {image.illustrative && <figcaption>{item?.referenceModel ? t("Illustrative image · example model","صورة توضيحية · موديل مشابه") : t("Illustrative image","صورة توضيحية")}</figcaption>}
    {!compact && newPreview && <figcaption>{t("Model reference photo","صورة مرجعية للموديل")}</figcaption>}
    {compact && !image.illustrative && image.sourceUrl && <figcaption><a href={image.sourceUrl}
      target="_blank" rel="noreferrer" title={image.sourceName+" · "+image.license}>
      {t("Photo credit","مصدر الصورة")}</a></figcaption>}
  </figure>;
}

export function ProductArtworkCredit({ product }) {
  const { t } = usePrefs();
  const item = mediaForProduct(product);
  const gallery = getProductGalleryMedia(product)[0];
  if(gallery?.categoryFallback) return null;
  if(gallery?.largeSrc) return <p className="product-credit small">
    <a href={gallery.sourceUrl} target="_blank" rel="noreferrer">{t("Image source","مصدر الصورة")}: <bdi>{gallery.sourceName}</bdi></a>
    {" · "}<a href={gallery.licenseUrl} target="_blank" rel="noreferrer">{gallery.license}</a>
    {" · "}{t("Resized for the catalog","اتعدّل حجمها للكتالوج")}
  </p>;
  if(item?.imageUrl) return <p className="product-credit small">
    <a href={item.source} target="_blank" rel="noreferrer">{t("Product image source","مصدر صورة المنتج")}</a>
  </p>;
  if(!item?.file) return null;
  if(item.kind==="illustration") return <p className="product-credit small">
    <a href={item.source} target="_blank" rel="noreferrer">{t("Illustration reference","مرجع الصورة التوضيحية")}{item.referenceModel && <>: <bdi>{item.referenceModel}</bdi></>}</a>
  </p>;
  return <p className="product-credit small">
    {t("Photo","الصورة")}: <bdi>{item.author}</bdi> · <a href={item.source} target="_blank" rel="noreferrer">{t("Original","الأصل")}</a>
    {" · "}<a href={item.licenseUrl} target="_blank" rel="noreferrer">{item.license}</a>
    {" · "}{t("Resized for the catalog","اتعدّل حجمها للكتالوج")}
  </p>;
}
