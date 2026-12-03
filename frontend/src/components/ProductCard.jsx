import { useState } from "react";
import { useShop } from "../shop.jsx";
import { usePrefs } from "../preferences.jsx";
import Icon from "./Icon.jsx";
import ProductArtwork, { ProductArtworkCredit } from "./ProductArtwork.jsx";

const highlight = { phones:["Battery","RAM","Camera"], laptops:["Processor","RAM","Storage"], headphones:["Battery life","Noise cancelling"] };

export default function ProductCard({ product, rank, onAdd, selectedId }) {
  const { t, label, nf, price, date } = usePrefs();
  const {savedIds, busy, loading, signedIn, toggleWishlist, addToCart, requireSignIn} = useShop();
  const [feedback, setFeedback] = useState(null);
  const canShop = Number.isSafeInteger(Number(product.id)) && Number(product.id) > 0;
  const saved = savedIds.has(Number(product.id));
  const heartLabel = saved ? t("Remove from wishlist", "شيل من المفضلة") : t("Save to wishlist", "احفظ في المفضلة");
  async function run(action, message) {
    if (!signedIn) {requireSignIn(); return;}
    setFeedback(null);
    try {
      const result = await action();
      if (result) setFeedback({kind:"is-ok", text:message});
    } catch {setFeedback({kind:"is-error", text:t("Could not save the change. Try again.", "التغيير متحفظش. جرّب تاني.")});}
  }
  const spec = [
    ["Brand",product.brand], ["Processor",product.processor],
    ["RAM",product.ram_gb,"GB"], ["Storage",product.storage_gb,"GB"],
    ["Screen",product.screen_inches,"inches"], ["Camera",product.camera_mp,"MP"],
    ["Battery",product.battery_mah,"mAh"], ["Battery life",product.battery_hours,"hours"],
    ["Noise cancelling",product.noise_cancelling == null ? null : label(product.noise_cancelling ? "Yes" : "No")],
  ].filter(([, value]) => value != null && value !== "");
  function row([key, value, unit]) {
    return <div key={key} className="spec-line"><dt>{label(key)}</dt><dd><bdi>{typeof value === "number" ? nf(value) : value}</bdi>{unit && <> <bdi>{label(unit)}</bdi></>}</dd></div>;
  }
  const selected = selectedId != null && selectedId === product.id;
  const replaces = selectedId != null && !selected;
  const sourced = product.price_url?.startsWith("https://") && product.verified_on;
  return <article className="card product-card">
    <div className="product-card-media"><ProductArtwork product={product} />
      {canShop && <button type="button" className="icon-button product-heart" aria-pressed={saved}
        title={heartLabel} aria-label={heartLabel + ": " + product.name} disabled={signedIn && (busy || loading)}
        onClick={() => run(() => toggleWishlist(product), saved ? t("Removed from wishlist.", "اتشال من المفضلة.") : t("Saved to wishlist.", "اتحفظ في المفضلة."))}>
        <Icon name={saved ? "heartFilled" : "heart"} size={21} />
      </button>}
    </div>
    <div className="product-body">
      <div className="product-meta">
        <bdi>{product.brand}</bdi>
        {rank === 1 && <span>{t("Best value","أفضل قيمة")}</span>}
        {product.value_score != null && <span>{t("Value score","تقييم القيمة")} {nf(product.value_score)}</span>}
      </div>
      <h3><bdi>{product.name}</bdi></h3>
      <div className="price-row">
        <strong><bdi>{product.price_egp == null ? t("Price unavailable","السعر غير متاح") : price(product.price_egp)}</bdi></strong>
        {product.price_egp != null && !sourced && <span className="status-chip warn">{t("Demo price","سعر تجريبي")}</span>}
      </div>
      <dl className="product-highlights">{(highlight[product.category] || []).map(key => spec.find(item => item[0] === key)).filter(Boolean).map(row)}</dl>
      <details className="product-details">
        <summary>{t("Details","التفاصيل")}</summary>
        <dl>{spec.map(row)}</dl>
        <ProductArtworkCredit product={product} />
        {product.review_url?.startsWith("https://") && product.review_excerpt && <p className="review" dir="auto">{product.review_excerpt}</p>}
        <div className="source-links">
          {[[product.spec_url,t("Specs source","مصدر المواصفات")], [product.price_url,t("Price source","مصدر السعر")],
            [product.review_url,t("Review source","مصدر المراجعة")]].filter(([url]) => url?.startsWith("https://"))
            .map(([url,text]) => <a key={text} href={url} target="_blank" rel="noreferrer">{text}</a>)}
        </div>
        {product.verified_on && <p className="small">{t("Source checked","التحقق من المصدر")}: {date(product.verified_on)}</p>}
        {product.last_updated && <p className="small">{t("Catalog updated","تحديث الكتالوج")}: {date(product.last_updated)}</p>}
      </details>
    </div>
    <div className="product-purchase-actions">
      {canShop && <button type="button" disabled={product.price_egp == null || (signedIn && (busy || loading))}
        onClick={() => run(() => addToCart(product), t("Added to cart.", "اتضاف للسلة."))}>
        <Icon name="cart" size={17} />{t("Add to cart","أضف للسلة")}
      </button>}
      {onAdd && <button type="button" className="secondary product-action" disabled={product.price_egp == null || selected} onClick={onAdd}>
        <Icon name={replaces ? "swap" : "plus"} size={17} />
        {selected ? t("In your plan","موجود في الخطة") : replaces ? t("Replace in plan","استبدل في الخطة") : t("Add to plan","أضف للخطة")}
      </button>}
      {feedback && <small role={feedback.kind === "is-error" ? "alert" : "status"} className={"product-purchase-message " + feedback.kind}>{feedback.text}</small>}
    </div>
  </article>;
}
