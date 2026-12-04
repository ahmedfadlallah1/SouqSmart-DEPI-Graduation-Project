import { useLayoutEffect, useRef } from "react";
import { usePrefs } from "../preferences.jsx";
import Icon from "./Icon.jsx";
import AccountMenu from "./AccountMenu.jsx";
import { useShop } from "../shop.jsx";

export default function AppHeader({ active, user, admin, onLogout, checkingSession, loginHref }) {
  const { t, language, theme, setLanguage, setTheme } = usePrefs();
  const {cart} = useShop();
  const header = useRef(null);
  useLayoutEffect(() => {
    const element = header.current;
    if (!element) return;
    const sheet = document.documentElement.style;
    const updateOffset = () => sheet.setProperty("--catalog-scroll-offset", Math.ceil(element.getBoundingClientRect().height + 10) + "px");
    const observer = new ResizeObserver(updateOffset);
    observer.observe(element);
    updateOffset();
    return () => {observer.disconnect(); sheet.removeProperty("--catalog-scroll-offset");};
  }, []);
  const { nf } = usePrefs();
  const shortcuts = [
    ["wishlist", t("Wishlist","المفضلة"), "heart"],
    ["cart", t("Cart","السلة"), "cart"],
    ["orders", t("Orders","طلباتي"), "orders"],
  ];
  const nav = [
    ["products", t("Products", "المنتجات"), "#/"],
    ["chat", t("Chat", "الشات"), "#/chat"],
    ["dashboard", admin ? t("Dashboard", "لوحة المتابعة") : t("Admin sign-in", "دخول الإدارة"), "#/admin"],
  ];
  const themeLabel = theme === "dark" ? t("Switch to light mode", "التبديل للوضع الفاتح") : t("Switch to dark mode", "التبديل للوضع الداكن");
  return <header className="topbar" ref={header}><div className="site-header">
    <a href="#/" className="site-brand" aria-label="SouqSmart"><span className="brand-icon"><Icon name="logo" /></span>
      <strong dir="ltr">SouqSmart</strong>
    </a>
    <nav className="site-nav" aria-label={t("Main navigation","التنقّل الرئيسي")}>
      {nav.map(([id, label, href]) => <a key={id} href={href} aria-current={active === id ? "page" : undefined}>{label}</a>)}
    </nav>
    <div className="header-tools">
      <label className="language-control">
        <span className="sr-only">{t("Language","اللغة")}</span>
        <select value={language} onChange={event => setLanguage(event.target.value)} aria-label={t("Language","اللغة")}>
          <option value="ar" lang="ar">العربية</option><option value="en" lang="en">English</option>
        </select>
      </label>
      <button type="button" className="icon-button" title={themeLabel} aria-label={themeLabel}
        onClick={() => setTheme(theme === "dark" ? "light" : "dark")}><Icon name={theme === "dark" ? "sun" : "moon"} size={19} /></button>
      <nav className="shop-shortcuts" aria-label={t("Shopping shortcuts","اختصارات التسوق")}>
        {shortcuts.map(([id, label, icon]) => {
          const quantity = id === "cart" ? cart.total_quantity : 0;
          return <a key={id} className={"icon-button shop-shortcut shortcut-" + id}
            href={"#/" + id} title={label} aria-current={active === id ? "page" : undefined}
            aria-label={quantity ? (t("Cart","السلة") + " (" + nf(quantity) + ")") : label}>
            <Icon name={icon} size={19} />
            {quantity > 0 && <span className="shop-cart-count" aria-hidden="true">{quantity > 99 ? "99+" : nf(quantity)}</span>}
          </a>;
        })}
      </nav>
      <AccountMenu user={user} admin={admin} onLogout={onLogout} checkingSession={checkingSession} loginHref={loginHref} />
    </div>
  </div></header>;
}
