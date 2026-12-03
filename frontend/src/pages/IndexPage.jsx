import { useEffect, useState } from "react";
import { fetchProducts } from "../api.js";
import ProductCard from "../components/ProductCard.jsx";
import { addToBasket, Basket, useBasket } from "../components/Basket.jsx";
import Icon from "../components/Icon.jsx";
import { usePrefs, useStored } from "../preferences.jsx";

const defaults = { category:"", minimum:"", maximum:"", order:"price-low" };
function numeric(raw) {
  const value = raw.trim().replace(/[٠-٩]/g,d => String(d.charCodeAt(0)-0x660))
    .replace(/[۰-۹]/g,d => String(d.charCodeAt(0)-0x6f0)).replace(/[,٬\s]/g,"").replace(/٫/g,".");
  return value ? Number(value) : null;
}

export default function IndexPage() {
  const { t, label, nf, issue } = usePrefs();
  const basket = useBasket();
  const [products,setProducts] = useState([]);
  const [loading,setLoading] = useState(true);
  const [error,setError] = useState(null);
  const [retry,setRetry] = useState(0);
  const [filters,setFilters] = useStored("souqsmart:catalog-filters",defaults);
  const { category,minimum,maximum,order } = {...defaults,...filters};
  function change(key,value) { setFilters(old => ({...defaults,...old,[key]:value})); }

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
    return () => { live=false; clearTimeout(timer); };
  },[retry]);

  const min = numeric(minimum), max = numeric(maximum);
  const invalid = [min,max].some(n => n != null && (!Number.isFinite(n) || n < 0)) || (min != null && max != null && min > max);
  const matches = invalid ? [] : products.filter(p => (!category || p.category===category) &&
    (min == null || (p.price_egp != null && p.price_egp>=min)) &&
    (max == null || (p.price_egp != null && p.price_egp<=max)));
  matches.sort((a,b) => (a.price_egp == null)-(b.price_egp == null) ||
    (a.price_egp-b.price_egp)*(order==="price-high" ? -1 : 1) || a.id-b.id);
  const selected = Object.fromEntries(basket.items.map(item => [item.category,item.id]));

  return <main className="page catalog-page">
    <section className="page-intro catalog-intro">
      <div><span className="eyebrow">{t("Electronics catalog","كتالوج الإلكترونيات")}</span>
        <h1>{t("Products","المنتجات")}</h1>
        <p>{t("Explore phones, laptops and headphones. Compare what matters to you.","استكشف الموبايلات واللابتوبات والسماعات وقارن المواصفات اللي تهمك.")}</p></div>
      <a className="button-link primary" href="#/chat"><Icon name="chat" size={18} />{t("Ask the shopping assistant","اسأل مساعد التسوّق")}</a>
    </section>
    <div className="catalog-controls">
      <div className="filters catalog-filters">
        <label><span className="filter-label-icon"><Icon name={({phones:"phone",laptops:"laptop",headphones:"headphones"})[category] ?? "logo"} size={16} />{t("Category","الفئة")}</span><select value={category} onChange={e=>change("category",e.target.value)}>
          <option value="">{t("All categories","كل الفئات")}</option>
          {["phones","laptops","headphones"].map(key => <option key={key} value={key}>{label(key)}</option>)}
        </select></label>
        <label>{t("Min. price (EGP)","أقل سعر (جنيه)")}<input inputMode="decimal" value={minimum} onChange={e=>change("minimum",e.target.value)} /></label>
        <label>{t("Max. price (EGP)","أعلى سعر (جنيه)")}<input inputMode="decimal" value={maximum} onChange={e=>change("maximum",e.target.value)} /></label>
        <label>{t("Sort by","الترتيب")}<select value={order} onChange={e=>change("order",e.target.value)}>
          <option value="price-low">{t("Price: low to high","السعر: الأقل أولًا")}</option>
          <option value="price-high">{t("Price: high to low","السعر: الأعلى أولًا")}</option>
        </select></label>
        <div className="filter-result"><span role="status">{!loading && !invalid && !error ? t(nf(matches.length)+" results",nf(matches.length)+" نتيجة") : " "}</span>
          {(category || minimum || maximum || order!=="price-low") && <button type="button" className="secondary" onClick={()=>setFilters(defaults)}>{t("Clear","مسح الفلاتر")}</button>}</div>
      </div>
      <Basket />
    </div>
    {invalid && <p className="error" role="alert">{t("Use valid prices; the minimum cannot exceed the maximum.","اكتب أسعار صحيحة؛ أقل سعر ما ينفعش يبقى أكبر من أعلى سعر.")}</p>}
    {loading && <p className="empty-state" role="status">{t("Loading products…","جاري تحميل المنتجات…")}</p>}
    {error && <div className="empty-state" role="alert"><p>{issue(error)}</p>
      <button type="button" onClick={()=>setRetry(n=>n+1)}>{t("Try again","حاول تاني")}</button></div>}
    {!loading && !error && !invalid && (matches.length ? <div className="cards catalog-grid">{matches.map(product =>
      <ProductCard key={product.id} product={product} selectedId={selected[product.category]} onAdd={()=>addToBasket(product)} />)}</div> :
      <p className="empty-state">{t("No products match these filters.","مفيش منتجات مطابقة للفلاتر.")}</p>)}
  </main>;
}
