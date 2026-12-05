import { useEffect, useState } from "react";
import ProductOffer, { PurchaseNote } from "../components/ProductOffer.jsx";
import { purchasePrice } from "../catalogOffer.mjs";
import Icon from "../components/Icon.jsx";
import ProductArtwork from "../components/ProductArtwork.jsx";
import { usePrefs } from "../preferences.jsx";
import { useShop } from "../shop.jsx";

const labels = {
  wishlist: ["Wishlist", "المفضلة", "Keep your favorite products in one place.", "احفظ المنتجات اللي عجبتك في مكان واحد."],
  cart: ["Cart", "السلة", "Review your items before placing a demo order.", "راجع اختياراتك قبل تأكيد الطلب التجريبي."],
  orders: ["My orders", "طلباتي", "See the items and totals from your previous demo orders.", "راجع المنتجات والإجماليات في طلباتك التجريبية السابقة."],
};

const empty = {
  wishlist: ["Your wishlist is empty", "المفضلة فاضية", "Save a product by selecting its heart in the catalog or chat.", "اضغط على القلب في الكتالوج أو الشات علشان تحفظ المنتج."],
  cart: ["Your cart is empty", "السلة فاضية", "Add something from the catalog, wishlist, or your shopping plan.", "ضيف منتج من الكتالوج أو المفضلة أو خطة المشتريات."],
  orders: ["No orders yet", "لسه مفيش طلبات", "Your confirmed demo orders will appear here.", "طلباتك التجريبية المؤكدة هتظهر هنا."],
};

function orderLink(id) { return "#/orders/" + encodeURIComponent(id); }

const shopIcon = { wishlist:"heart", cart:"cart", orders:"orders" };

function EmptyState({ page }) {
  const { t } = usePrefs();
  const [title, titleAr, detail, detailAr] = empty[page];
  return <section className="card shop-empty">
    <span className="shop-hero-icon"><Icon name={shopIcon[page]} size={25} /></span>
    <h2>{t(title, titleAr)}</h2>
    <p>{t(detail, detailAr)}</p>
    <a className="button-link" href="#/">{t("Browse products", "تصفّح المنتجات")}</a>
  </section>;
}

function RequestFailure({ error, retry }) {
  const { t } = usePrefs();
  return <div className="card shop-state" role="alert">
    <p>{error?.status === 404
      ? t("This order is not available.", "الطلب ده مش متاح.")
      : t("We couldn’t load this page. Please try again.", "مقدرناش نحمّل الصفحة. جرّب تاني.")}</p>
    {error?.status === 404
      ? <a href="#/orders">{t("Back to my orders", "ارجع لطلباتي")}</a>
      : <button type="button" className="secondary" onClick={retry}>{t("Try again", "جرّب تاني")}</button>}
  </div>;
}

function WishList({ items, busy, perform }) {
  const { t } = usePrefs();
  if (!items.length) return <EmptyState page="wishlist" />;
  return <div className="shop-wishlist-grid">
    {items.map(product => <article key={product.id} className="card shop-wish-card">
      <ProductArtwork product={product} />
      <div className="shop-wish-info">
        <small><bdi>{product.brand}</bdi></small>
        <h2><bdi>{product.name}</bdi></h2>
        <ProductOffer product={product} placement="wishlist" />
      </div>
      <div className="shop-wish-actions">
        <PurchaseNote product={product} id={"wish-offer-" + product.id} />
        <button type="button" aria-describedby={purchasePrice(product) == null ? "wish-offer-" + product.id : undefined} disabled={busy || purchasePrice(product) == null}
          onClick={() => perform("add", product)}>{t("Add to cart", "أضف للسلة")}</button>
        <button type="button" className="secondary" disabled={busy}
          aria-label={t("Remove from wishlist", "إزالة من المفضلة") + ": " + product.name}
          onClick={() => perform("remove", product)}>{t("Remove", "إزالة")}</button>
      </div>
    </article>)}
  </div>;
}

function OrderConfirmation({ order }) {
  const { t, date, price } = usePrefs();
  return <section className="card shop-confirmation" aria-live="polite">
    <span className="shop-confirm-icon"><span aria-hidden="true">✓</span></span>
    <div><h2>{t("Demo order confirmed", "اتأكد الطلب التجريبي")}</h2>
      <p><bdi>{order.id}</bdi> <span aria-hidden="true"> · </span> {date(order.created_at, true)} <span aria-hidden="true"> · </span> <bdi>{price(order.total_egp)}</bdi></p>
    </div>
    <a className="button-link" href={orderLink(order.id)}>{t("View order", "عرض الطلب")}</a>
  </section>;
}

function Cart({ cart, busy, perform, order }) {
  const { t, nf, price } = usePrefs();
  const available = cart.can_checkout !== false && cart.items.every(line => line.unit_price_egp != null);
  return <>
    {order && <OrderConfirmation order={order} />}
    {!cart.items.length ? <EmptyState page="cart" /> :
      <div className="shop-cart-layout">
        <section className="card shop-cart-items" aria-label={t("Cart items", "منتجات السلة")}>
          <header className="shop-section-head"><h2>{t("Your items", "منتجاتك")}</h2>
            <span>{t("Items:", "عدد القطع:")} <bdi>{nf(cart.total_quantity)}</bdi></span></header>
          <ul className="shop-lines">
            {cart.items.map(({ product, quantity, unit_price_egp, line_total_egp }) =>
              <li className="shop-line" key={product.id}>
                <ProductArtwork product={product} compact />
                <div className="shop-line-main">
                  <h3><bdi>{product.name}</bdi></h3>
                  <p>{unit_price_egp == null ? t("Price unavailable", "السعر مش متاح") :
                    <>{t("Unit price:", "سعر القطعة:")} <bdi>{price(unit_price_egp)}</bdi></>}</p>
                  <button className="shop-remove" type="button" disabled={busy}
                    aria-label={t("Remove from cart", "احذف من السلة") + ": " + product.name}
                    onClick={() => perform("quantity", product.id, 0)}>{t("Remove", "حذف")}</button>
                </div>
                <div className="shop-quantity" aria-label={t("Quantity", "الكمية") + ": " + product.name}>
                  <button type="button" className="secondary" disabled={busy || quantity <= 1}
                    aria-label={t("Decrease quantity", "قلّل الكمية") + ": " + product.name}
                    onClick={() => perform("quantity", product.id, quantity - 1)}>−</button>
                  <output aria-label={t("Quantity", "الكمية")}><bdi>{nf(quantity)}</bdi></output>
                  <button type="button" className="secondary" disabled={busy || quantity >= 99 || unit_price_egp == null}
                    aria-label={t("Increase quantity", "زوّد الكمية") + ": " + product.name}
                    onClick={() => perform("quantity", product.id, quantity + 1)}>+</button>
                </div>
                <strong className="shop-line-total"><bdi>{line_total_egp == null ? "—" : price(line_total_egp)}</bdi></strong>
              </li>)}
          </ul>
        </section>
        <aside className="card shop-summary">
          <h2>{t("Cart summary", "ملخص السلة")}</h2>
          <dl className="shop-summary-total"><div><dt>{t("Cart total", "إجمالي السلة")}</dt>
            <dd><strong><bdi>{price(cart.total_egp)}</bdi></strong></dd></div></dl>
          <p className="shop-demo-note">{t("This is a demo order. No payment will be collected and nothing will be shipped.", "ده طلب تجريبي. مش هيتخصم أي مبلغ ومفيش شحن فعلي.")}</p>
          {!available && <p className="shop-quiet">{t("Remove items without a price before confirming.", "احذف المنتجات اللي سعرها مش متاح قبل التأكيد.")}</p>}
          <button type="button" disabled={busy || !available}
            onClick={() => perform("checkout")}>{t("Confirm demo order", "تأكيد طلب تجريبي")}</button>
        </aside>
      </div>}
  </>;
}

function OrderHistory({ items }) {
  const { t, date, price } = usePrefs();
  if (!items.length) return <EmptyState page="orders" />;
  return <ol className="shop-orders-list">
    {items.map(order => <li key={order.id} className="card shop-order-card">
      <span className="shop-hero-icon"><Icon name="orders" /></span>
      <div><h2>{t("Order", "طلب")} <bdi>{order.id}</bdi></h2>
        <time dateTime={order.created_at}>{date(order.created_at, true)}</time></div>
      <strong className="shop-price"><bdi>{price(order.total_egp)}</bdi></strong>
      <a href={orderLink(order.id)} className="shop-order-link" aria-label={t("View order", "عرض الطلب") + ": " + order.id}>{t("View order", "عرض الطلب")}</a>
    </li>)}
  </ol>;
}

function OrderDetails({ order }) {
  const { t, date, nf, price } = usePrefs();
  return <div className="shop-cart-layout">
    <section className="card shop-cart-items" aria-label={t("Order items", "منتجات الطلب")}>
      <header className="shop-section-head"><h2>{t("Order items", "منتجات الطلب")}</h2></header>
      <ul className="shop-lines">
        {order.items.map(item =>
          <li className="shop-line shop-line-order" key={item.product_id}>
            <ProductArtwork product={{ id: item.product_id, name: item.name, brand: item.brand, category: item.category }} compact />
            <div className="shop-line-main"><h3><bdi>{item.name}</bdi></h3>
              <p>{t("Unit price:", "سعر القطعة:")} <bdi>{price(item.unit_price_egp)}</bdi></p></div>
            <span>{t("Quantity:", "الكمية:")} <bdi>{nf(item.quantity)}</bdi></span>
            <strong className="shop-line-total"><bdi>{price(item.line_total_egp)}</bdi></strong>
          </li>)}
      </ul>
    </section>
    <aside className="card shop-summary">
      <span className="status-chip ok">{t("Demo order", "طلب تجريبي")}</span>
      <h2>{t("Order summary", "ملخص الطلب")}</h2>
      <p className="shop-quiet"><time dateTime={order.created_at}>{date(order.created_at, true)}</time></p>
      <dl className="shop-summary-total"><div><dt>{t("Order total", "إجمالي الطلب")}</dt>
        <dd><strong><bdi>{price(order.total_egp)}</bdi></strong></dd></div></dl>
      <p className="shop-demo-note">{t("No payment or delivery.", "من غير دفع أو توصيل.")}</p>
    </aside>
  </div>;
}

export default function ShopPage({ page, orderId }) {
  const shop = useShop();
  const { t } = usePrefs();
  const [message, setMessage] = useState(null);
  const [placedOrder, setPlacedOrder] = useState(null);
  const [request, setRequest] = useState({ key:null });
  const [retry, setRetry] = useState(0);
  const { getOrder, listOrders } = shop;
  const currentOrderRequest = (orderId ? "detail:" + orderId : "list") + ":" + retry;

  useEffect(() => {
    setMessage(null);
    setPlacedOrder(null);
  }, [page, orderId]);

  useEffect(() => {
    if (page !== "orders") return;
    let active = true;
    const action = orderId ? getOrder(orderId) : listOrders();
    action.then(data => { if (active) setRequest({key:currentOrderRequest, data}); },
      error => { if (active) setRequest({key:currentOrderRequest, error}); });
    return () => { active = false; };
  }, [page, orderId, currentOrderRequest, getOrder, listOrders]);

  async function perform(action, value, quantity) {
    setMessage(null);
    try {
      if (action === "add") {
        if (await shop.addToCart(value)) setMessage("added");
      } else if (action === "remove") await shop.toggleWishlist(value);
      else if (action === "quantity") await shop.setQuantity(value, quantity);
      else if (action === "checkout") setPlacedOrder(await shop.checkout());
    } catch (error) {
      setMessage(action === "checkout" ? "checkoutError" : "error");
    }
  }

  const [title, titleAr, subtitle, subtitleAr] = labels[page];
  const isDetail = page === "orders" && !!orderId;
  const loading = page === "orders" ? request.key !== currentOrderRequest : shop.loading;
  const error = page === "orders" ? request.error : shop.error;
  const busy = !!shop.busy;

  return <main className="page shop-page">
    {isDetail && <a className="shop-back" href="#/orders">{t("Back to my orders", "ارجع لطلباتي")}</a>}
    <header className="page-intro shop-intro">
      <span className="shop-hero-icon"><Icon name={shopIcon[page]} size={27} /></span>
      <div><h1>{isDetail ? t("Order details", "تفاصيل الطلب") : t(title, titleAr)}</h1>
        <p>{isDetail ? t("Items and prices as confirmed at the time of ordering.", "المنتجات والأسعار زي ما كانت وقت تأكيد الطلب.") : t(subtitle, subtitleAr)}</p>
        {isDetail && !loading && !error && request.data && <p className="shop-order-reference">
          {t("Order number:", "رقم الطلب:")} <bdi>{request.data.id}</bdi>
        </p>}
      </div>
    </header>

    {message === "added" && <div className="shop-feedback shop-feedback-ok" role="status">
      {t("Added to your cart. It is still in your wishlist.", "اتضاف للسلة ولسه محفوظ في المفضلة.")}
      <a href="#/cart">{t("Open cart", "افتح السلة")}</a></div>}
    {(message === "checkoutError" || message === "error") && <p className="error shop-feedback" role="alert">
      {message === "checkoutError" ?
        t("We couldn’t confirm the order. Check your cart and try again.", "مقدرناش نأكد الطلب. راجع السلة وجرّب تاني.") :
        t("We couldn’t save that change. Try again.", "مقدرناش نحفظ التغيير. جرّب تاني.")}</p>}
    {loading ? <p className="card shop-state" role="status">{t("Loading…", "جاري التحميل…")}</p> :
      error ? <RequestFailure error={error} retry={page === "orders" ? () => setRetry(x => x + 1) : () => shop.reload()} /> :
      page === "wishlist" ? <WishList items={shop.wishlist} busy={busy} perform={perform} /> :
      page === "cart" ? <Cart cart={shop.cart} busy={busy} perform={perform} order={placedOrder} /> :
      isDetail ? <OrderDetails order={request.data} /> : <OrderHistory items={request.data} />}
  </main>;
}
