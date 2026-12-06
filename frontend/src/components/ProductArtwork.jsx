import { useState } from "react";
import { usePrefs } from "../preferences.jsx";
import Icon from "./Icon.jsx";
import { getProductGalleryMedia } from "../productGalleryMedia.mjs";
import media from "./productMedia.json";
import "../styles/product-artwork.css";

const categoryIcon = { phones:"phone", laptops:"laptop", headphones:"headphones" };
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
  const gallery = getProductGalleryMedia(product)[0];
  const newPreview = gallery?.largeSrc ? gallery : null;
  const referenceVariant = gallery?.referenceVariant;
  const [failed,setFailed] = useState(null);
  const originalSrc = item?.file ? import.meta.env.BASE_URL + "product-media/" + item.file :
    item?.imageUrl?.startsWith("https://") ? item.imageUrl : null;
  const src = gallery?.src ?? originalSrc;
  const hasImage = src && failed!==src;
  const category = product.category ?? item?.category;
  return <figure className={"product-art"+(compact?" product-art-compact":"")} data-category={category}
    data-image-kind={hasImage ? item.kind : "icon"} data-stage={hasImage ? item.stage : undefined} data-model={product.name}>
    <div className="product-art-frame">
      {hasImage ? <img src={src} loading="lazy" decoding="async" referrerPolicy={item.imageUrl ? "no-referrer" : undefined} width={newPreview?.previewWidth ?? item.width ?? 440} height={newPreview?.previewHeight ?? item.height ?? 330} alt={referenceVariant ? gallery.modelNote : product.name}
        onError={()=>setFailed(src)} /> :
        <Icon name={categoryIcon[category] ?? "logo"} size={compact?24:50} />}
      {!compact && category && <span className="category-tag">{label(category)}</span>}
    </div>
    {hasImage && item.kind==="illustration" && <figcaption>{item.referenceModel ? t("Illustrative image · example model","صورة توضيحية · موديل مشابه") : t("Illustrative image","صورة توضيحية")}</figcaption>}
    {hasImage && referenceVariant && <figcaption>{t("Reference photo · Lightning case", "صورة مرجعية · علبة Lightning")}</figcaption>}
    {hasImage && !compact && newPreview && !gallery.retailer && <figcaption>{t("Model reference photo","صورة مرجعية للموديل")}</figcaption>}
    {hasImage && compact && !gallery?.retailer && (newPreview || item.kind==="photo") && <figcaption><a href={newPreview?.sourceUrl ?? item.source}
      target="_blank" rel="noreferrer" title={(newPreview?.sourceName ?? item.author)+" · "+(newPreview?.license ?? item.license)}>
      {t("Photo credit","مصدر الصورة")}</a></figcaption>}
  </figure>;
}

export function ProductArtworkCredit({ product }) {
  const { t } = usePrefs();
  const item = mediaForProduct(product);
  const gallery = getProductGalleryMedia(product)[0];
  if(gallery?.referenceVariant) return <p className="product-credit small">{t(gallery.modelNote, gallery.modelNoteAr)}</p>;
  if(gallery?.largeSrc && !gallery.retailer) return <p className="product-credit small">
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
