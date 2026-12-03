import { useEffect, useState } from "react";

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
  // The planned purchase has one slot per category; adding another fills the same slot.
  write({ ...basket, items: [...basket.items.filter(x => x.category !== category), { id, name, category, price_egp }] });
}

export function Basket() {
  const [basket, setBasket] = useState(read);
  useEffect(() => {
    const listener = e => setBasket(e.detail);
    const otherTab = e => { if (e.key === key) setBasket(read()); };
    window.addEventListener(event, listener);
    window.addEventListener("storage", otherTab);
    return () => { window.removeEventListener(event, listener); window.removeEventListener("storage", otherTab); };
  }, []);
  const total = basket.items.reduce((sum, p) => sum + p.price_egp, 0);
  const budget = Number(basket.budget);
  const remaining = budget - total;
  const amount = n => n.toLocaleString("en-EG") + " جنيه";
  return <details className="shopping-basket" dir="rtl">
    <summary>قائمة المشتريات ({basket.items.length}) · {amount(total)}</summary>
    <label>الميزانية الكلية <input type="number" min="0" value={basket.budget}
      onChange={e => write({ ...basket, budget: e.target.value })} /></label>
    <p>اختار منتج من كل فئة. إضافة اختيار جديد من نفس الفئة بتبدّل القديم.</p>
    {!basket.items.length && <p>القائمة فاضية.</p>}
    <ul>{basket.items.map(p => <li key={p.id}>
      <bdi>{p.name}</bdi> · {amount(p.price_egp)}{" "}
      <button type="button" className="secondary" onClick={() =>
        write({ ...basket, items: basket.items.filter(x => x.id !== p.id) })}>شيل</button>
    </li>)}</ul>
    <p>الإجمالي: {amount(total)}
      {budget > 0 && (remaining >= 0 ? " · المتبقي: " + amount(remaining) : " · فوق الميزانية بـ " + amount(-remaining))}
    </p>
    <small>القائمة للتخطيط، والأسعار بتتحفظ وقت الإضافة، مش أسعار شراء لحظية.</small>
  </details>;
}
