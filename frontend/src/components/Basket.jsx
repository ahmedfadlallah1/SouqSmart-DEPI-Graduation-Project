import { useEffect, useRef, useState } from "react";
import { usePrefs } from "../preferences.jsx";
import Icon from "./Icon.jsx";
import { useShop } from "../shop.jsx";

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
  const { signedIn, busy, loading, addPlan, requireSignIn } = useShop();
  const inFlight = useRef(false);
  const [feedback, setFeedback] = useState(null);
  const total = basket.items.reduce((sum,p) => sum + p.price_egp, 0);
  const budget = Number(basket.budget);
  const remaining = budget - total;

  async function transferToCart() {
    if (!basket.items.length || busy || loading || inFlight.current) return;
    if (!signedIn) {
      requireSignIn();
      return;
    }
    inFlight.current = true;
    setFeedback({ type: "pending" });
    try {
      const result = await addPlan(basket.items);
      setFeedback(result ? { type: "success", count: basket.items.length } : null);
    } catch {
      setFeedback({ type: "error" });
    } finally {
      inFlight.current = false;
    }
  }

  return <details className="shopping-basket">
    <summary><Icon name="basket" size={18} /><strong>{t("Shopping plan","خطة المشتريات")} ({nf(basket.items.length)})</strong>
      <bdi>{price(total)}</bdi></summary>
    <div className="basket-content">
      <p>{t("Plan your budget with one product per category. A new choice replaces the previous one in the plan. Nothing goes to your cart until you add it.",
        "خطّط لميزانيتك بمنتج واحد لكل فئة. الاختيار الجديد بيستبدل القديم في الخطة. المنتجات مش بتروح للسلة إلا لما تضيفها.")}</p>
      <label>{t("Total budget","الميزانية الكلية")} <input type="number" min="0" value={basket.budget}
        onChange={e => write({ ...basket, budget:e.target.value })} /></label>
      {!basket.items.length && <p>{t("Your plan is empty.","خطتك فاضية.")}</p>}
      {basket.items.length > 0 && <ul>{basket.items.map(p => <li key={p.id}>
        <bdi>{p.name}</bdi><bdi>{price(p.price_egp)}</bdi><button type="button" className="secondary" onClick={() =>
          write({ ...basket, items:basket.items.filter(x => x.id !== p.id) })}>{t("Remove from plan","شيل من الخطة")}</button>
      </li>)}</ul>}
      {budget > 0 && <p>{remaining >= 0 ? t("Budget left","المتبقي من الميزانية") : t("Over budget","الزيادة عن الميزانية")}: <bdi>{price(Math.abs(remaining))}</bdi></p>}
      <small>{t("The plan uses saved prices. Your cart uses current catalog prices.",
        "الخطة بتستخدم الأسعار اللي حفظتها، والسلة بتحسب بأسعار الكتالوج الحالية.")}</small>
      {basket.items.length > 0 && <div className="price-row">
        <button type="button" disabled={busy || loading || feedback?.type === "pending"} onClick={transferToCart}>
          {feedback?.type === "pending" ? t("Adding to cart…","جاري الإضافة للسلة…") : t("Add plan to cart","أضف الخطة للسلة")}
        </button>
        {!signedIn && <small>{t("Sign in required to add the plan to your cart.","سجّل الدخول علشان تضيف الخطة للسلة.")}</small>}
      </div>}
      {feedback?.type === "success" && <p role="status">{t(
        `Added ${nf(feedback.count)} to your cart. Your plan is unchanged.`,
        `اتضاف ${nf(feedback.count)} للسلة. خطتك زي ما هي.`
      )} <a href="#/cart">{t("View cart","عرض السلة")}</a></p>}
      {feedback?.type === "error" && <p className="error" role="alert">{t(
        "Could not add the plan to your cart. Your plan is unchanged. Try again.",
        "ما قدرناش نضيف الخطة للسلة. خطتك زي ما هي. جرّب تاني."
      )}</p>}
    </div>
  </details>;
}
