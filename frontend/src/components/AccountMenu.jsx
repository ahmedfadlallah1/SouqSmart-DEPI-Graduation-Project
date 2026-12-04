import { useEffect, useRef, useState } from "react";
import { usePrefs } from "../preferences.jsx";
import AccountAvatar from "./AccountAvatar.jsx";
import Icon from "./Icon.jsx";

export default function AccountMenu({ user, admin, onLogout, checkingSession, loginHref }) {
  const { t } = usePrefs();
  const [open, setOpen] = useState(false);
  const wrapper = useRef(null);
  const trigger = useRef(null);
  useEffect(() => {
    if (!open) return;
    function outside(event) {
      if (!wrapper.current?.contains(event.target)) setOpen(false);
    }
    function keyboard(event) {
      if (event.key === "Escape") {
        setOpen(false);
        trigger.current?.focus();
      }
    }
    const close = () => setOpen(false);
    document.addEventListener("pointerdown", outside);
    document.addEventListener("focusin", outside);
    document.addEventListener("keydown", keyboard);
    window.addEventListener("hashchange", close);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("focusin", outside);
      document.removeEventListener("keydown", keyboard);
      window.removeEventListener("hashchange", close);
    };
  }, [open]);
  const label = t("Account", "الحساب");
  return <div className="account-menu" ref={wrapper}>
    <button type="button" className="icon-button account-trigger" ref={trigger}
      aria-label={label} title={label} aria-expanded={open} aria-controls="account-options"
      onClick={() => setOpen(value => !value)}>
      {user ? <AccountAvatar user={user} /> : <Icon name="person" size={19} />}
    </button>
    {open && <div id="account-options" className="account-pop">
      {user ? <>
        <div className="account-identity">
          <strong dir="auto">{user.name || t("Your account", "حسابك")}</strong>
          <bdi className="account-id" dir="ltr" title={user.email}>{user.email}</bdi>
        </div>
        <a href="#/profile" onClick={() => setOpen(false)}><Icon name="person" size={18} />{t("Profile", "الملف الشخصي")}</a>
        <button type="button" onClick={() => {setOpen(false); onLogout();}}>{t("Sign out", "تسجيل الخروج")}</button>
      </> : checkingSession ? <span role="status">{t("Account unavailable or loading", "الحساب غير متاح أو جاري تحميله")}</span> : <a href={loginHref} onClick={() => setOpen(false)}>{t("Sign in with Google", "الدخول بجوجل")}</a>}
      <a href="#/orders" className="account-orders-mobile" onClick={() => setOpen(false)}><Icon name="orders" size={18} />{t("Orders", "طلباتي")}</a>
      {!admin && <a href="#/admin" onClick={() => setOpen(false)}>{t("Admin sign-in", "دخول الإدارة")}</a>}
    </div>}
  </div>;
}
