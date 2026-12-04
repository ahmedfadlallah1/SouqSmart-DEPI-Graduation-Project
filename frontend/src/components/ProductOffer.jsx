import { usePrefs } from "../preferences.jsx";
import { purchasePrice, stockStatus, verifiedPrice } from "../catalogOffer.mjs";

export function StockLabel({ product }) {
  const { t } = usePrefs();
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

export default function ProductOffer({ product }) {
  const { t, price } = usePrefs();
  const amount = verifiedPrice(product);
  return <div className="product-offer">
    <div className="price-row">
      <strong><bdi>{amount == null ? t("Price not verified", "السعر غير مؤكّد") : price(amount)}</bdi></strong>
      {amount != null && <a className="status-chip ok" href={product.price_url} target="_blank" rel="noopener noreferrer">{t("Verified price", "سعر موثّق")}</a>}
    </div>
    <StockLabel product={product} />
  </div>;
}
