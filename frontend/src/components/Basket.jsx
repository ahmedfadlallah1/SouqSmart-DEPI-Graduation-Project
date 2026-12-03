import { useEffect, useState } from "react";
import { usePrefs } from "../preferences.jsx";
import Icon from "./Icon.jsx";

const key = "souqsmart:basket:v1";
const event = "souqsmart-basket-updated";
function read() {
  try {
    const value = JSON.parse(localStorage.getItem(key));
    if (value && Array.isArray(value.items)) return value;
  } catch { /* invalid or disabled storage */ }
  return { budget: "", items: [] };
}
function write(basket) {
  try { localStorage.setItem(key, JSON.stringify(basket)); } catch { /* keep UI usable */ }
  window.dispatchEvent(new CustomEvent(event, { detail: basket }));
}
export function addToBasket(product) {
  if (!Number.isFinite(product.price_egp)) return;
  const basket = read();
  const { id, name, category, price_egp } = product;
  write({ ...basket, items: [...basket.items.filter(x => x.category !== category), { id, name, category, price_egp }] });
}
export function useBasket() {
  const [basket, setBasket] = useState(read);
  useEffect(() => {
    const listener = e => setBasket(e.detail);
    const otherTab = e => { if (e.key === key) setBasket(read()); };
    window.addEventListener(event, listener);
    window.addEventListener("storage", otherTab);
    return () => { window.removeEventListener(event, listener); window.removeEventListener("storage", otherTab); };
  }, []);
  return basket;
}
export function Basket() {
  const basket = useBasket();
  const { t, nf, price } = usePrefs();
  const total = basket.items.reduce((sum,p) => sum + p.price_egp, 0);
  const budget = Number(basket.budget);
  const remaining = budget - total;
  return <details className="shopping-basket">
    <summary><Icon name="basket" size={18} /><strong>{t("Shopping list","قائمة المشتريات")} ({nf(basket.items.length)})</strong>
      <bdi>{price(total)}</bdi></summary>
    <div className="basket-content">
      <label>{t("Total budget","الميزانية الكلية")} <input type="number" min="0" value={basket.budget}
        onChange={e => write({ ...basket, budget:e.target.value })} /></label>
      <p>{t("One choice per category. A new choice replaces the old one.","اختيار واحد لكل فئة. المنتج الجديد بيستبدل الاختيار القديم.")}</p>
      {!basket.items.length && <p>{t("Your list is empty.","القائمة فاضية.")}</p>}
      {basket.items.length > 0 && <ul>{basket.items.map(p => <li key={p.id}>
        <bdi>{p.name}</bdi><bdi>{price(p.price_egp)}</bdi><button type="button" className="secondary" onClick={() =>
          write({ ...basket, items:basket.items.filter(x => x.id !== p.id) })}>{t("Remove","إزالة")}</button>
      </li>)}</ul>}
      {budget > 0 && <p>{remaining >= 0 ? t("Budget left","المتبقي") : t("Over budget","زيادة عن الميزانية")}: <bdi>{price(Math.abs(remaining))}</bdi></p>}
      <small>{t("Saved catalog prices are not live offers.","الأسعار المحفوظة من الكتالوج، مش عروض لحظية.")}</small>
    </div>
  </details>;
}
