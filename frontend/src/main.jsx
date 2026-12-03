import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { clearSessionToken, fetchCurrentUser, fetchMonitoring, getSessionToken } from "./api.js";
import { Preferences, usePrefs } from "./preferences.jsx";
import AppHeader from "./components/AppHeader.jsx";
import IndexPage from "./pages/IndexPage.jsx";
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
        /^#\/orders\/[A-Za-z0-9_-]{1,80}$/.test(next)) return next;
  }
  return (hash === "#/chat?focus=1" || ["profile", "wishlist", "cart", "orders"].includes(routeFor(hash))) ? hash : "#/chat";
}

function App() {
  const { t } = usePrefs();
  const [hash,setHash] = useState(window.location.hash);
  const [user,setUser] = useState(null);
  const [admin,setAdmin] = useState(false);
  const [checkingSession,setCheckingSession] = useState(Boolean(getSessionToken()));
  const [sessionProblem,setSessionProblem] = useState(false);
  useEffect(() => {
    const onChange = () => setHash(window.location.hash);
    window.addEventListener("hashchange",onChange);
    return ()=>window.removeEventListener("hashchange",onChange);
  },[]);
  const loadSession = useCallback(async () => {
    if (!getSessionToken()) return;
    setCheckingSession(true);
    setSessionProblem(false);
    try { setUser(await fetchCurrentUser()); }
    catch (problem) {
      if (problem.status === 401) clearSessionToken();
      else setSessionProblem(true);
    } finally { setCheckingSession(false); }
  },[]);
  useEffect(() => { loadSession(); }, [loadSession]);
  const handleLogin = useCallback(signedInUser => {
    setUser(signedInUser); window.location.hash = afterLogin(window.location.hash);
  },[]);
  const logout = useCallback(() => {
    clearSessionToken(); setUser(null); window.location.hash="#/";
  },[]);
  const page = routeFor(hash);
  const isShop = ["wishlist", "cart", "orders"].includes(page);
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
    <AppHeader active={page} user={user} admin={admin} onLogout={logout} />
    {page==="dashboard" ? <AdminPage onAdminChange={setAdmin} /> : page==="products" ? <IndexPage /> :
      checkingSession ? <p className="loading-page" role="status">{t("Loading…","جاري التحميل…")}</p> :
      sessionProblem ? <main className="page"><p className="error" role="alert">{t("Could not load your account.","تعذّر تحميل الحساب.")}</p>
        <button type="button" className="secondary" onClick={loadSession}>{t("Try again","جرّب تاني")}</button></main> :
      user ? (page==="profile" ? <ProfilePage key={user.sub} user={user} onSaved={updated => setUser(current => current?.sub === updated.sub ? updated : current)} /> :
        isShop ? <ShopPage page={page} orderId={orderId} /> : <UserPage user={user} focusComposer={hash === "#/chat?focus=1"} />) :
        <LoginPage onLogin={handleLogin} purpose={isShop ? page : undefined} />}
  </ShopProvider>;
}
createRoot(document.getElementById("root")).render(<Preferences><App /></Preferences>);
