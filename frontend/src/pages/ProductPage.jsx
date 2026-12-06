import { useEffect, useRef, useState } from "react";
import { fetchProductDetails, subscribeRetailerPrices } from "../api.js";
import { verifiedPrice, stockStatus } from "../catalogOffer.mjs";
import CatalogEvidence from "../components/CatalogEvidence.jsx";
import ProductGallery from "../components/ProductGallery.jsx";
import StoreOfferLink from "../components/StoreOfferLink.jsx";
import { hasObservedOfferTimeout } from "../offerNavigation.mjs";
import { usePrefs } from "../preferences.jsx";
import { getProductGalleryMedia } from "../productGalleryMedia.mjs";
import "../styles/product-page.css";

function RetailerPrice({ product, offer, children }) {
  const { t, price, date, ar } = usePrefs();
  const rawAmount = offer ? offer.price_egp : verifiedPrice(product);
  const amount = Number.isFinite(rawAmount) && rawAmount > 0 ? rawAmount : null;
  const byFeed = offer?.updated_by_feed ?? Boolean(product.price_feed_updated_at);
  const checked = offer?.checked_on ?? product.price_feed_updated_at ?? product.price_checked_on;
  const store = offer?.store ?? product.price_store;
  const linkTimedOut = hasObservedOfferTimeout(offer?.url ?? product.price_url);
  const stock = linkTimedOut ? "unknown" : (offer?.stock ?? stockStatus(product));
  const checkedWithSource = Boolean(checked && store && (offer?.url || product.price_url));
  const [englishNote, arabicNote] = (!offer || offer.id === "catalog" ? product.price_note ?? "" : "").split(" | ");
  const sourceNote = ar ? arabicNote || englishNote : englishNote;
  return <>
    <p className="detail-price"><bdi>{amount != null ? price(amount) : t("Price not verified", "السعر غير متحقق منه")}</bdi></p>
    <div className="detail-offer-status">
      {amount != null && <span className={"status-chip " + (linkTimedOut ? "neutral" : "ok")}>
        {linkTimedOut ? t("Last recorded price","آخر سعر مسجّل") : t("Verified price","سعر موثّق")}</span>}
      <span className={"status-chip " + (stock==="in_stock" && checkedWithSource ? "ok" : stock==="out_of_stock" && checkedWithSource ? "bad" : "neutral")}>
        {stock === "in_stock" && checkedWithSource ? t("In stock at retailer","متوفر عند المتجر") :
          stock === "out_of_stock" && checkedWithSource ? t("Out of stock at retailer","غير متوفر عند المتجر") :
          t("Stock not confirmed", "التوفر غير مؤكد")}
      </span>
    </div>
    {children}
    {(store || checked || offer) && <dl className="detail-merchant-facts">
      {store && <div><dt>{t("Price source","مصدر السعر")}</dt><dd><bdi>{store}</bdi></dd></div>}
      {offer?.seller && <div><dt>{t("Seller","البائع")}</dt><dd><bdi>{offer.seller}</bdi></dd></div>}
      {checked && <div><dt>{byFeed ? t("Last update from retailer","آخر تحديث من المتجر") : t("Last verified","آخر تحقق")}</dt><dd><bdi>{date(checked, byFeed)}{byFeed ? " UTC" : ""}</bdi></dd></div>}
      {offer && <div><dt>{t("Shipping","الشحن")}</dt><dd><bdi>{offer.shipping_egp == null
        ? t("Not confirmed","غير مؤكد") : offer.shipping_egp === 0 ? t("Free","مجاني") : price(offer.shipping_egp)}</bdi></dd></div>}
    </dl>}
    {sourceNote && <details className="detail-terms"><summary>{t("Listing details", "تفاصيل العرض")}</summary><p dir="auto">{sourceNote}</p></details>}
    {offer?.terms && <p className="detail-terms" dir="auto">{t("Price condition","شرط السعر")}: <bdi>{offer.terms}</bdi></p>}
  </>;
}

function Hardware({ product }) {
  const { t, label, nf } = usePrefs();
  const fields = [
    ["Processor",product.processor], ["RAM",product.ram_gb,"GB"], ["Storage",product.storage_gb,"GB"],
    ["Screen",product.screen_inches,"inches"], ["Camera",product.camera_mp,"MP"], ["Battery",product.battery_mah,"mAh"],
    ["Battery life",product.battery_hours,"hours"], ["Noise cancelling",product.noise_cancelling == null ? null : label(product.noise_cancelling ? "Yes" : "No")],
  ].filter(([, value]) => value != null && value !== "");
  return <section className="detail-section" aria-labelledby="device-specs">
    <h2 id="device-specs">{t("Specifications","المواصفات")}</h2>
    {fields.length === 0 ? <p>{t("No verified specifications to display.","مفيش مواصفات متاحة للعرض.")}</p> :
      <dl className="detail-specs">{fields.map(([name,value,unit]) => <div key={name}>
        <dt>{label(name)}</dt><dd><bdi>{typeof value === "number" ? nf(value) : value}</bdi>{unit && <> <bdi>{label(unit)}</bdi></>}</dd>
      </div>)}</dl>}
  </section>;
}

export default function ProductPage({ id }) {
  const { t, label, nf } = usePrefs();
  const title = useRef(null);
  const [state, setState] = useState({ status: "loading" });
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    let timer = setTimeout(() => {
      controller.abort();
      setState({ status: "error" });
    }, 9000);
    setState({ status: "loading" });
    fetchProductDetails(id, controller.signal).then(data => {
      clearTimeout(timer);
      if (!controller.signal.aborted) setState(data?.product?.id === id
        ? { status: "ready", data } : { status: "missing" });
    }).catch(problem => {
      clearTimeout(timer);
      if (!controller.signal.aborted) setState({ status: problem.status === 404 ? "missing" : "error" });
    });
    const unsubscribe = subscribeRetailerPrices(() => {
      fetchProductDetails(id, controller.signal).then(data => {
        if (!controller.signal.aborted && data?.product?.id === id) setState({status:"ready", data});
      }).catch(() => {});
    });
    return () => { clearTimeout(timer); controller.abort(); unsubscribe(); };
  }, [id, retry]);
  useEffect(() => { window.scrollTo({ top: 0, behavior: "instant" }); }, [id]);
  const data = state.data;
  const product = data?.product;
  useEffect(() => {
    if (!product) return;
    title.current?.focus({ preventScroll:true });
    const previous = document.title;
    document.title = product.name + " | SouqSmart";
    return () => { document.title = previous; };
  }, [product?.name]);
  const offers = data?.offers ?? [];
  const offer = offers.find(item => item.id === data?.primary_offer_id);
  const media = product ? getProductGalleryMedia(product) : [];
  const specs = product ? [
    product.ram_gb != null ? t(nf(product.ram_gb) + " GB RAM", "رام " + nf(product.ram_gb) + " جيجابايت") : "",
    product.storage_gb != null ? t(nf(product.storage_gb) + " GB storage", "مساحة " + nf(product.storage_gb) + " جيجابايت") : "",
    product.spec_status === "verified" && product.processor ? product.processor : "",
  ].filter(Boolean) : [];
  return <main className="page product-page">
    <nav className="detail-back" aria-label={t("Product navigation","التنقّل في صفحة المنتج")}>
      <a href="#/">{t("Back to products","الرجوع للمنتجات")}</a>{product && <span aria-hidden="true">/</span>}
      {product && <span>{label(product.category)}</span>}
    </nav>
    {state.status !== "ready" ? <section className="detail-section" aria-live="polite">
      <h1>{state.status === "missing" ? t("Product not found","المنتج مش موجود") : t("Product details","تفاصيل المنتج")}</h1>
      {state.status === "loading" && <p role="status">{t("Loading product…","بنحمّل بيانات الجهاز…")}</p>}
      {state.status === "error" && <><p role="alert">{t("Could not load this product.","تعذّر تحميل المنتج.")}</p>
        <button type="button" onClick={()=>setRetry(n=>n+1)}>{t("Try again","جرّب تاني")}</button></>}
    </section> : <>
      <div className="product-hero-grid">
        <header className="detail-intro">
          <p className="detail-kicker"><bdi>{product.brand}</bdi><span>·</span>{label(product.category)}</p>
          <h1 ref={title} tabIndex={-1}><bdi>{product.name}</bdi></h1>
          {product.spec_variant && <p className="detail-exact-variant"><span>{t("Variant","النسخة")}:</span> <bdi>{product.spec_variant}</bdi></p>}
          {product.spec_status !== "verified" && <p className="detail-variant-note">{t("Exact variant not independently verified.","النسخة الدقيقة مش متحقّق منها.")}</p>}
        </header>
        <div className="detail-gallery"><ProductGallery product={product} media={media} /></div>
        <section className="detail-buy" aria-labelledby="retailer-offer">
          <h2 id="retailer-offer">{t("Retailer offer","عرض المتجر")}</h2>
          <RetailerPrice product={product} offer={offer}>
          {offer ? <div className="detail-buy-actions"><StoreOfferLink productId={id} offerId={offer.id} url={offer.url} model={product.name} variant={product.spec_variant} placement="product_details" />
            <p>{t("Payment and delivery are handled by the retailer.","الدفع والتوصيل عند المتجر.")}</p>
            {offers.length > 1 && <button type="button" className="secondary" onClick={()=>document.getElementById("retailer-list")?.scrollIntoView()}>
              {t("See all known offers","شوف كل العروض المسجّلة")}</button>}
          </div> : <p className="detail-variant-note">{t("No verified retailer link is available for this listing.",
            "مفيش رابط متجر متحقّق منه للعرض ده.")}</p>}
          </RetailerPrice>
          <p className="detail-snapshot">{t("Recorded catalog information. Prices may change at the store.",
            "دي بيانات مسجّلة في الكتالوج. السعر ممكن يتغيّر عند المتجر.")}</p>
          {specs.length > 0 && <ul className="detail-highlight">{specs.map(item => <li key={item}><bdi>{item}</bdi></li>)}</ul>}
        </section>
      </div>
      {offers.length > 1 && <section id="retailer-list" className="detail-section" aria-labelledby="retailer-list-heading">
        <h2 id="retailer-list-heading">{t("Recorded store offers","عروض المتاجر المسجّلة")}</h2>
        <p>{data.rank_includes_shipping ? t("Available prices sorted including known shipping.","الأسعار المتوفرة مترتّبة مع الشحن المعروف.") :
          t("Sorted by item price when available. Shipping may change the total.","الترتيب حسب سعر المنتج لو متاح. الشحن ممكن يغيّر الإجمالي.")}</p>
        <ul className="detail-offers">{offers.map(item => <li key={item.id}>
          <RetailerPrice product={product} offer={item} />
          <StoreOfferLink productId={id} offerId={item.id} url={item.url} model={product.name} variant={product.spec_variant} placement="product_details" />
        </li>)}</ul>
      </section>}
      <Hardware product={product} />
      <section className="detail-section" aria-labelledby="detail-sources">
        <h2 id="detail-sources">{t("Sources and reviews","المصادر والمراجعات")}</h2>
        <CatalogEvidence product={product} hidePrice />
      </section>
    </>}
  </main>;
}
