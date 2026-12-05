import { usePrefs } from "../preferences.jsx";
import { merchantMark } from "./merchantMark.mjs";
import "../styles/live-offers.css";

function MerchantMark({ store }) {
  const asset = merchantMark(store);
  return <span className="market-mark" aria-hidden="true">
    {asset ? <img src={import.meta.env.BASE_URL + "merchant-marks/" + asset} alt="" width="42" height="42" />
      : <svg viewBox="0 0 24 24" focusable="false" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round">
        <path d="M4 10v10h16V10M3 10l2-5h14l2 5H3Zm7 10v-6h4v6" />
      </svg>}
  </span>;
}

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
      </header>
      <ul>
        {search.offers.map(offer => <li key={offer.url}>
          <div className="market-entry">
            <div className="market-merchant">
              <MerchantMark store={offer.store} />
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
          <a className="market-cta" href={offer.url} target="_blank" rel="noopener noreferrer">
            {t("View offer", "شوف العرض")}<span aria-hidden="true">↗</span></a>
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
