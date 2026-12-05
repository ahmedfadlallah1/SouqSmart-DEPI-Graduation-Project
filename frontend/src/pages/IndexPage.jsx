import { useEffect, useRef, useState } from "react";
import { fetchProducts, subscribeRetailerPrices } from "../api.js";
import ProductCard from "../components/ProductCard.jsx";
import CatalogComparison from "../components/CatalogComparison.jsx";
import CatalogAdvertisement, { hasCatalogAdvertisement } from "../components/CatalogAdvertisement.jsx";
import { CATALOG_AD_AFTER } from "../catalogAdConfig.mjs";
import { purchasePrice, verifiedPrice } from "../catalogOffer.mjs";
import { addToBasket, Basket, useBasket } from "../components/Basket.jsx";
import Icon from "../components/Icon.jsx";
import Souqi from "../components/Souqi.jsx";
import { usePrefs, useStored } from "../preferences.jsx";

import "../styles/home.css";

const categories = [
  {key:"phones", icon:"phone", file:"souq-8.jpg", en:"Phones", ar:"موبايلات"},
  {key:"laptops", icon:"laptop", file:"souq-18.jpg", en:"Laptops", ar:"لابتوبات"},
  {key:"headphones", icon:"headphones", file:"souq-28.jpg", en:"Headphones", ar:"سماعات"},
];
const asset = (path) => import.meta.env.BASE_URL + path;
function heroAsset(theme, size) {
  return asset("home-media/hero-" + (theme === "light" ? "light-" : "") + size + ".webp");
}
const defaults = { query:"", minimum:"", maximum:"", order:"price-low", orderableOnly:false };
function numeric(raw) {
  const value = raw.trim().replace(/[٠-٩]/g,d => String(d.charCodeAt(0)-0x660))
    .replace(/[۰-۹]/g,d => String(d.charCodeAt(0)-0x6f0)).replace(/[,٬\s]/g,"").replace(/٫/g,".");
  return value ? Number(value) : null;
}

export default function IndexPage() {
  const { t, label, nf, issue, theme } = usePrefs();
  useEffect(() => {
    const preloadOtherTheme = () => {
      const image = new Image();
      image.fetchPriority = "low";
      const size = window.matchMedia("(max-width: 740px)").matches ? "mobile" : "desktop";
      image.src = heroAsset(theme === "dark" ? "light" : "dark", size);
    };
    // Defer the alternate image so the visible banner always has priority.
    if (window.requestIdleCallback) {
      const task = window.requestIdleCallback(preloadOtherTheme, {timeout: 1500});
      return () => window.cancelIdleCallback(task);
    }
    const task = window.setTimeout(preloadOtherTheme, 250);
    return () => window.clearTimeout(task);
  }, [theme]);
  const basket = useBasket();
  const [products,setProducts] = useState([]);
  const [compareIds,setCompareIds] = useState([]);
  const compared = compareIds.map(id => products.find(p => p.id === id)).filter(Boolean);
  function toggleCompare(product) {
    setCompareIds(ids => {
      if (ids.includes(product.id)) return ids.filter(id => id !== product.id);
      const first = products.find(p => p.id === ids[0]);
      if (first?.category && first.category !== product.category) return [product.id];
      return ids.length >= 3 ? ids : [...ids, product.id];
    });
  }
  const [loading,setLoading] = useState(true);
  const [error,setError] = useState(null);
  const [retry,setRetry] = useState(0);
  const [filters,setFilters] = useStored("souqsmart:catalog-filters",defaults);
  // A new catalog visit starts at All products; only prices and sorting persist.
  const [category,setCategory] = useState("");
  const { query,minimum,maximum,order,orderableOnly } = {...defaults,...filters};
  function change(key,value) {
    setFilters(old => {
      return {...defaults,...old,[key]:value};
    });
  }

  const results = useRef(null);
  const grid = useRef(null);
  function reveal(ref) {
    requestAnimationFrame(() => {
      const target = ref.current || results.current;
      target?.focus({ preventScroll:true });
      target?.scrollIntoView({block:"start", behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth"});
    });
  }
  function chooseCategory(key) {
    setCategory(current => current === key ? "" : key);
    reveal(results);
  }

  useEffect(() => {
    let live = true, timer;
    setError(null); setLoading(true);
    async function run(attempt) {
      try { const data = await fetchProducts(); if(live) { setProducts(data); setLoading(false); } }
      catch(problem) {
        if(!live) return;
        if(attempt < 2) timer = setTimeout(() => run(attempt+1),900*(attempt+1));
        else { setError(problem); setLoading(false); }
      }
    }
    run(0);
    const unsubscribe = subscribeRetailerPrices(() => {
      fetchProducts().then(data => { if (live) { setProducts(data); setError(null); }
      }).catch(() => {});
    });
    return () => { live=false; clearTimeout(timer); unsubscribe(); };
  },[retry]);

  const terms = String(query || "").normalize("NFKC").toLocaleLowerCase().trim().split(/\s+/).filter(Boolean);
  const min = numeric(minimum), max = numeric(maximum);
  const invalid = [min,max].some(n => n != null && (!Number.isFinite(n) || n < 0)) || (min != null && max != null && min > max);
  const matches = invalid ? [] : products.filter(p => terms.every(term => (p.brand + " " + p.name).normalize("NFKC").toLocaleLowerCase().includes(term)) && (!category || p.category === category) &&
    (!orderableOnly || purchasePrice(p) != null) &&
    (min == null || (verifiedPrice(p) != null && verifiedPrice(p) >= min)) &&
    (max == null || (verifiedPrice(p) != null && verifiedPrice(p) <= max)));
  matches.sort((a,b) => Number(purchasePrice(a) == null) - Number(purchasePrice(b) == null) ||
    (verifiedPrice(a) == null)-(verifiedPrice(b) == null) ||
    (verifiedPrice(a)-verifiedPrice(b))*(order==="price-high" ? -1 : 1) || a.id-b.id);
  const selected = Object.fromEntries(basket.items.map(item => [item.category,item.id]));
  const useAdPlacement = hasCatalogAdvertisement() && matches.length > CATALOG_AD_AFTER;
  const card = product => (
    <ProductCard key={product.id} product={product} selectedId={selected[product.category]} onAdd={()=>addToBasket(product)} onCompare={()=>toggleCompare(product)}
      compared={compareIds.includes(product.id)} compareDisabled={compared.length >= 3 && compared[0].category === product.category} />
  );

  return <main className="page catalog-page">
    <section className="home-hero" aria-labelledby="home-title">
      <picture key={theme} className="home-hero-art" aria-hidden="true">
        <source media="(max-width: 740px)" srcSet={heroAsset(theme, "mobile")} />
        <img src={heroAsset(theme, "desktop")} alt="" fetchPriority="high" />
      </picture>
      <div className="home-hero-content">
        <span className="home-hero-brand">SouqSmart</span>
        <h1 id="home-title">{t("Which device fits your budget?","إيه الجهاز المناسب لميزانيتك؟")}</h1>
        <p>{t("Compare phones, laptops and headphones, or ask the assistant what suits you.","قارن الموبايلات واللابتوبات والسماعات، أو اسأل المساعد عن اللي يناسبك")}</p>
        <div className="home-hero-actions">
          <a className="button-link primary" href="#/chat?focus=1"><Icon name="chat" size={18} />{t("Ask the shopping assistant","اسأل مساعد التسوق")}</a>
          <button type="button" onClick={()=>reveal(grid)}>{t("Browse products","تصفّح المنتجات")}</button>
        </div>
      </div>
    </section>
    <section className="home-categories" aria-labelledby="category-title">
      <div className="home-categories-heading">
        <h2 id="category-title">{t("Shop by category","تسوّق حسب الفئة")}</h2>
      </div>
      <div className="home-category-grid">
        {categories.map(({key,icon,file,en,ar}) => <button type="button" key={key} aria-pressed={category===key}
          className="home-category" onClick={()=>chooseCategory(key)}>
          <span className="home-category-image" aria-hidden="true">
            <Icon name={icon} size={28} />
            <img src={asset("product-media/"+file)} alt="" loading="lazy" decoding="async" onError={event=>{event.currentTarget.hidden=true;}}/>
          </span>
          <span>{t(en,ar)}</span>
        </button>)}
      </div>
    </section>
    <Souqi />
    <section className="home-results" ref={results} tabIndex={-1} aria-labelledby="catalog-title">
      <div className="home-results-heading">
        <h2 id="catalog-title">{t("Products","المنتجات")}</h2>
        <button type="button" className="secondary home-all-products" aria-pressed={!category} onClick={()=>chooseCategory("")}>
          {t("All products","كل المنتجات")}
        </button>
      </div>
    <div className="catalog-controls">
      <div className="filters catalog-filters">
        <label>{t("Search the catalog","ابحث في الكتالوج")}<input type="search" value={query} onChange={e=>change("query",e.target.value)}
          placeholder={t("Brand or model","الماركة أو الموديل")} maxLength={100} /></label>
        <label><span className="filter-label-icon"><Icon name={({phones:"phone",laptops:"laptop",headphones:"headphones"})[category] ?? "logo"} size={16} />{t("Category","الفئة")}</span><select value={category} onChange={e=>setCategory(e.target.value)}>
          <option value="">{t("All categories","كل الفئات")}</option>
          {["phones","laptops","headphones"].map(key => <option key={key} value={key}>{label(key)}</option>)}
        </select></label>
        <label>{t("Min. price (EGP)","أقل سعر (جنيه)")}<input inputMode="decimal" value={minimum} onChange={e=>change("minimum",e.target.value)} /></label>
        <label>{t("Max. price (EGP)","أعلى سعر (جنيه)")}<input inputMode="decimal" value={maximum} onChange={e=>change("maximum",e.target.value)} /></label>
        <label>{t("Sort by","الترتيب")}<select value={order} onChange={e=>change("order",e.target.value)}>
          <option value="price-low">{t("Price: low to high","السعر: الأقل أولًا")}</option>
          <option value="price-high">{t("Price: high to low","السعر: الأعلى أولًا")}</option>
        </select></label>
        <div className="filter-result"><label className="orderable-filter"><input type="checkbox" checked={orderableOnly}
          onChange={e=>change("orderableOnly",e.target.checked)} />{t("Available to order only","متاح للطلب فقط")}</label><span role="status">{!loading && !invalid && !error ? t(nf(matches.length)+" results",nf(matches.length)+" نتيجة") : " "}</span>
          {(query || category || minimum || maximum || orderableOnly || order!=="price-low") && <button type="button" className="secondary" onClick={()=>{setCategory(""); setFilters(defaults);}}>{t("Clear","مسح الفلاتر")}</button>}</div>
      </div>
      <Basket />
    </div>
    <CatalogComparison products={compared} clear={()=>setCompareIds([])} />
    {invalid && <p className="error" role="alert">{t("Use valid prices; the minimum cannot exceed the maximum.","اكتب أسعار صحيحة؛ أقل سعر ما ينفعش يبقى أكبر من أعلى سعر.")}</p>}
    {loading && <p className="empty-state" role="status">{t("Loading products…","جاري تحميل المنتجات…")}</p>}
    {error && <div className="empty-state" role="alert"><p>{issue(error)}</p>
      <button type="button" onClick={()=>setRetry(n=>n+1)}>{t("Try again","حاول تاني")}</button></div>}
    {!loading && !error && !invalid && (matches.length ? <>
      <div className="cards catalog-grid home-product-grid" ref={grid} tabIndex={-1} role="group" aria-labelledby="catalog-title">
        {(useAdPlacement ? matches.slice(0, CATALOG_AD_AFTER) : matches).map(card)}
      </div>
      {useAdPlacement && <>
        <CatalogAdvertisement />
        <div className="cards catalog-grid home-product-grid" role="group" aria-labelledby="catalog-title">
          {matches.slice(CATALOG_AD_AFTER).map(card)}
        </div>
      </>}
    </> : <p className="empty-state">{t("No products match these filters.","مفيش منتجات مطابقة للفلاتر.")}</p>)}
    </section>
  </main>;
}
