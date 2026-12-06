import { usePrefs } from "../preferences.jsx";
import MerchantMark from "./MerchantMark.jsx";
import StoreOfferLink from "./StoreOfferLink.jsx";
import "../styles/live-offers.css";

export default function LiveOffers({ search, onChoose, busy }) {
  const { t, price, date } = usePrefs();
  if (!search || typeof search.model !== "string") return null;
  const queryName = <bdi>{search.model}{search.variant && <> · {search.variant}</>}</bdi>;
  if (search.status === "expired") return <p className="market-expired">
    {t("External offers aren't kept in history. Ask again for updated prices.", "العروض الخارجية مش بتتحفظ في السجل. اسأل تاني عشان تجيب أسعار أحدث.")}
  </p>;
  return <section className="market-results" aria-label={t("External offers", "عروض خارج الكتالوج")}>
    {search.status === "ambiguous" && search.variants?.length > 0 && <>
      <strong>{queryName}</strong>
      <div className="market-variants">
        {search.variants.map(variant => <button type="button" className="secondary" key={variant} disabled={busy}
          onClick={() => onChoose(t("Find the price of ", "دور على سعر ") + search.model + " " + variant)}>
          <bdi>{variant}</bdi>
        </button>)}
      </div>
    </>}
    {search.status === "results" && Array.isArray(search.offers) && <div className="market-card">
      <header className="market-header">
        <span className="market-kicker">{t("Store offers", "عروض المتاجر")}</span>
        <strong>{queryName}</strong>
        {search.ranking && <small>{search.ranking === "total"
          ? t("Comparable new offers ranked by price including shipping.", "ترتيب العروض الجديدة المتكافئة شامل الشحن.")
          : t("Comparable new offers ranked by item price. Shipping may change the total.", "ترتيب العروض الجديدة بسعر المنتج؛ الشحن ممكن يغيّر الإجمالي.")}</small>}
        {search.partial === true && <small>{t("Some store results were unavailable, so this list may be incomplete.", "نتائج بعض المتاجر ما ظهرتش، فالقائمة ممكن تكون ناقصة.")}</small>}
      </header>
      <ul>
        {search.offers.map(offer => <li key={offer.url}>
          <div className="market-entry">
            <div className="market-merchant">
              <MerchantMark store={offer.store} href={offer.url} />
              <div>
                <strong><bdi>{offer.store}</bdi></strong>
                {offer.seller && offer.seller !== offer.store && <small><bdi>{offer.seller}</bdi></small>}
              </div>
            </div>
            <bdi className="market-amount">{price(offer.price)}</bdi>
          </div>
          <div className="market-facts">
            <span className="market-stock">{t("In stock at last check", "متاح وقت آخر تحقق")}</span>
            <span>{t("Shipping:", "الشحن:")} <bdi>{offer.shipping == null
              ? t("Unknown", "غير معروف") : price(offer.shipping)}</bdi></span>
            {offer.total != null && <span>{t("Total:", "الإجمالي:")} <bdi>{price(offer.total)}</bdi></span>}
          </div>
          <small>{t("Checked:", "آخر تحقق:")} <bdi>{date(offer.checked_at, true)} UTC</bdi></small>
          {!offer.condition && <small>{t("Item condition not confirmed · not ranked", "حالة الجهاز غير مؤكدة · خارج الترتيب")}</small>}
          {offer.conditional && <small>{t("Conditional price · not ranked", "السعر مشروط · خارج الترتيب")}{offer.terms && <> · <bdi>{offer.terms}</bdi></>}</small>}
          <StoreOfferLink url={offer.url} model={search.model} variant={search.variant} placement="chat" compact track={false} className="market-cta" />
        </li>)}
      </ul>
      <footer className="market-source">
        <small><a href="https://pricelens.store/" target="_blank" rel="noopener noreferrer">
          {t("Prices by PriceLens", "الأسعار من PriceLens")}</a></small>
        <small>{t("Check the final price at the store.", "اتأكد من السعر النهائي عند المتجر.")}</small>
      </footer>
    </div>}
    {search.status !== "results" && search.manual_url?.startsWith("https://www.google.com/search?") && <>
      <a href={search.manual_url} target="_blank" rel="noopener noreferrer">{t("Search Google yourself", "ابحث بنفسك على Google")}</a>
      <small>{t("This link opens a search, not a verified offer.", "الرابط بيفتح بحث، مش عرض سعر مؤكد.")}</small>
    </>}
  </section>;
}
