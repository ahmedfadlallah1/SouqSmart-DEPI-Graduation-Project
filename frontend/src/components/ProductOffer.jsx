import StoreOfferLink from "./StoreOfferLink.jsx";
import { hasObservedOfferTimeout } from "../offerNavigation.mjs";
import { usePrefs } from "../preferences.jsx";
import { purchasePrice, stockStatus, verifiedPrice } from "../catalogOffer.mjs";

export function StockLabel({ product }) {
  const { t } = usePrefs();
  if (hasObservedOfferTimeout(product.price_url)) return <span className="product-stock" data-stock="unknown">
    {t("Retailer availability needs rechecking","محتاجين نتأكد من التوفر عند المتجر")}</span>;
  const status = stockStatus(product);
  return <span className="product-stock" data-stock={status}>
    {status === "in_stock" ? <>{t("In stock at", "متاح لدى")} <bdi>{product.price_store}</bdi></> :
      status === "out_of_stock" ? <>{t("Out of stock at", "نفد لدى")} <bdi>{product.price_store}</bdi></> :
      t("Availability unknown", "التوفر غير معروف")}
  </span>;
}

export function PurchaseNote({ product, id }) {
  const { t } = usePrefs();
  if (purchasePrice(product) != null) return null;
  return <small id={id} className="product-purchase-message">
    {stockStatus(product) === "out_of_stock"
      ? t("Can't add to cart: this store is out of stock.", "لا يمكن الإضافة للسلة: المنتج نفد لدى المتجر.")
      : verifiedPrice(product) == null
        ? t("Can't add to cart without a verified price.", "لا يمكن الإضافة للسلة بدون سعر مؤكّد.")
        : t("Can't add to cart until availability is confirmed.", "لا يمكن الإضافة للسلة قبل تأكيد التوفر.")}
  </small>;
}

export default function ProductOffer({ product, placement = "catalog", showStoreLink = true }) {
  const { t, price, date } = usePrefs();
  const amount = verifiedPrice(product);
  return <div className="product-offer">
    <div className="price-row">
      <strong><bdi>{amount == null ? t("Price not verified", "السعر غير مؤكّد") : price(amount)}</bdi></strong>
      {amount != null && <span className="status-chip ok">{hasObservedOfferTimeout(product.price_url) ? t("Last recorded price","آخر سعر مسجّل") : t("Verified price", "سعر موثّق")}</span>}
    </div>
    <StockLabel product={product} />
    {product.price_feed_updated_at && <small className="product-price-updated">{t("Retailer updated", "تحديث من المتجر")}: <bdi>{date(product.price_feed_updated_at,true)} UTC</bdi></small>}
    {showStoreLink && amount != null && <StoreOfferLink productId={product.id} url={product.price_url} model={product.name} variant={product.spec_variant} placement={placement} compact />}
  </div>;
}
