import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { fetchCurrentUser, fetchMonitoring, signOut } from "./api.js";
import { Preferences, usePrefs } from "./preferences.jsx";
import { StoreLinksProvider } from "./components/StoreOfferLink.jsx";
import AppHeader from "./components/AppHeader.jsx";
import IndexPage from "./pages/IndexPage.jsx";
import ProductPage from "./pages/ProductPage.jsx";
import { idFromProductRoute, takeCatalogReturn } from "./productRoute.mjs";
import LoginPage from "./pages/LoginPage.jsx";
import UserPage from "./pages/UserPage.jsx";
import AdminPage from "./pages/AdminPage.jsx";
import ProfilePage from "./pages/ProfilePage.jsx";
import ShopPage from "./pages/ShopPage.jsx";
import { ShopProvider } from "./shop.jsx";
import "./styles/app.css";
import "./styles/shop-pages.css";
import "./styles/shop-integrations.css";

function routeFor(hash) {
  if (idFromProductRoute(hash) !== null) return "product";
  if (hash === "#/profile") return "profile";
  if (hash === "#/admin" || hash === "#/monitoring") return "dashboard";
  if (hash === "#/chat" || hash === "#/chat?focus=1" || hash === "#/login" || hash.startsWith("#/login?")) return "chat";
  if (hash === "#/wishlist") return "wishlist";
  if (hash === "#/cart") return "cart";
  if (hash === "#/orders" || /^#\/orders\/[A-Za-z0-9_-]{1,80}$/.test(hash)) return "orders";
  return "products";
}
function afterLogin(hash) {
  if (hash.startsWith("#/login?")) {
    const next = new URLSearchParams(hash.slice(hash.indexOf("?") + 1)).get("next") || "";
    if (["#/", "#/wishlist", "#/cart", "#/profile", "#/orders", "#/chat", "#/chat?focus=1"].includes(next) ||
        /^#\/orders\/[A-Za-z0-9_-]{1,80}$/.test(next) || idFromProductRoute(next) !== null) return next;
  }
  return (hash === "#/chat?focus=1" || ["profile", "wishlist", "cart", "orders"].includes(routeFor(hash))) ? hash : "#/chat";
}

function App() {
  const { t } = usePrefs();
  const [hash,setHash] = useState(window.location.hash);
  const [user,setUser] = useState(null);
  const [admin,setAdmin] = useState(false);
  const [checkingSession,setCheckingSession] = useState(true);
  const [logoutProblem,setLogoutProblem] = useState(false);
  const [sessionProblem,setSessionProblem] = useState(false);
  useEffect(() => {
    const onChange = () => setHash(window.location.hash);
    window.addEventListener("hashchange",onChange);
    return ()=>window.removeEventListener("hashchange",onChange);
  },[]);
  const loadSession = useCallback(async () => {
    try { sessionStorage.removeItem("souqsmartSessionToken"); } catch { /* Old token is no longer used. */ }
    setCheckingSession(true);
    setSessionProblem(false);
    try { setUser(await fetchCurrentUser()); }
    catch (problem) {
      if (problem.status === 401) setUser(null);
      else setSessionProblem(true);
    } finally { setCheckingSession(false); }
  },[]);
  useEffect(() => {
    loadSession();
    const onRestore = event => { if (event.persisted) loadSession(); };
    window.addEventListener("pageshow", onRestore);
    return () => window.removeEventListener("pageshow", onRestore);
  }, [loadSession]);
  const handleLogin = useCallback(signedInUser => {
    setUser(signedInUser); window.location.hash = afterLogin(window.location.hash);
  },[]);
  useEffect(() => {
    if (!checkingSession && user && hash.startsWith("#/login")) {
      let saved = "";
      try {
        saved = sessionStorage.getItem("souqsmartGoogleReturn") || "";
        sessionStorage.removeItem("souqsmartGoogleReturn");
      } catch { /* Use the default route when browser storage is unavailable. */ }
      window.location.replace(hash.includes("finish=1") ? afterLogin("#/login?next=" + encodeURIComponent(saved)) : afterLogin(hash));
    }
  }, [checkingSession, hash, user]);
  const logout = useCallback(async () => {
    setLogoutProblem(false);
    try {
      await signOut();
      setUser(null);
      window.location.hash = "#/";
    } catch {
      setLogoutProblem(true);
    }
  },[]);
  const page = routeFor(hash);
  const visitedCatalog = useRef(false);
  const previousPage = useRef(null);
  const currentProductId = idFromProductRoute(hash);
  if (page === "products") visitedCatalog.current = true;
  useLayoutEffect(() => {
    const prev = previousPage.current;
    previousPage.current = page;
    if (prev === "product" && page === "products") {
      const returnTo = takeCatalogReturn();
      if (returnTo) {
        const frame = requestAnimationFrame(() => {
          document.querySelector('[data-product-link="' + Number(returnTo.id) + '"]')?.focus({preventScroll:true});
          window.scrollTo({top:returnTo.top, behavior:"instant"});
        });
        return () => cancelAnimationFrame(frame);
      }
    } else if (page !== "product" && page !== "products") takeCatalogReturn();
  }, [page]);
  const isShop = ["wishlist", "cart", "orders"].includes(page);
  let next = afterLogin(hash);
  if (hash === "#/login?failed=1" || hash === "#/login?finish=1") {
    try {
      const stored = sessionStorage.getItem("souqsmartGoogleReturn");
      if (stored) next = afterLogin("#/login?next=" + encodeURIComponent(stored));
    } catch { /* The default stays chat. */ }
  }
  const orderId = page === "orders" ? hash.split("/")[2] : undefined;
  useEffect(() => {
    const adminPassword = sessionStorage.getItem("adminPassword");
    if (page === "dashboard" || !adminPassword || admin) return;
    let active = true;
    fetchMonitoring(adminPassword).then(() => { if (active) setAdmin(true); }).catch(problem => {
      if (active && [401, 403].includes(problem.status)) sessionStorage.removeItem("adminPassword");
    });
    return () => { active = false; };
  }, [page, admin]);
  return <ShopProvider key={user?.sub || "guest"} user={user}>
    <AppHeader active={page==="product" ? "products" : page} user={user} admin={admin} onLogout={logout} checkingSession={checkingSession || sessionProblem}
      loginHref={"#/login?next=" + encodeURIComponent(hash || "#/")} />
    {logoutProblem && <div className="page" role="alert">{t("Could not sign out. Your session is still active.", "تعذّر تسجيل الخروج. الجلسة لسه شغّالة.")}
      <button type="button" className="secondary" onClick={logout}>{t("Try again","حاول تاني")}</button></div>}
    {sessionProblem && page === "products" && <div className="page" role="alert">{t("Could not load your account.", "تعذّر تحميل الحساب.")}
      <button type="button" className="secondary" onClick={loadSession}>{t("Try again","حاول تاني")}</button></div>}
    {(page === "products" || (page === "product" && visitedCatalog.current)) &&
      <div hidden={page !== "products"} inert={page !== "products" ? "" : undefined}><IndexPage /></div>}
    {page==="dashboard" ? <AdminPage onAdminChange={setAdmin} /> : page==="products" ? null :
      page==="product" ? <ProductPage key={currentProductId} id={currentProductId} /> :
      checkingSession ? <p className="loading-page" role="status">{t("Loading…","جاري التحميل…")}</p> :
      sessionProblem ? <main className="page"><p className="error" role="alert">{t("Could not load your account.","تعذّر تحميل الحساب.")}</p>
        <button type="button" className="secondary" onClick={loadSession}>{t("Try again","جرّب تاني")}</button></main> :
      user ? (page==="profile" ? <ProfilePage key={user.sub} user={user} onSaved={updated => setUser(current => current?.sub === updated.sub ? updated : current)} /> :
        isShop ? <ShopPage page={page} orderId={orderId} /> : <UserPage user={user} focusComposer={hash === "#/chat?focus=1"} />) :
        <LoginPage onLogin={handleLogin} returnTo={next} failedRedirect={hash.includes("failed=1")} purpose={routeFor(next)} />}
  </ShopProvider>;
}
createRoot(document.getElementById("root")).render(<Preferences><StoreLinksProvider><App /></StoreLinksProvider></Preferences>);
