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
import "./styles/app.css";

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
    setUser(signedInUser); window.location.hash = window.location.hash === "#/profile" ? "#/profile" : "#/chat";
  },[]);
  const logout = useCallback(() => {
    clearSessionToken(); setUser(null); window.location.hash="#/";
  },[]);
  const page = hash==="#/profile" ? "profile" : hash==="#/admin"||hash==="#/monitoring" ? "dashboard" : hash==="#/chat"||hash==="#/login" ? "chat" : "products";
  useEffect(() => {
    const adminPassword = sessionStorage.getItem("adminPassword");
    if (page === "dashboard" || !adminPassword || admin) return;
    let active = true;
    fetchMonitoring(adminPassword).then(() => { if (active) setAdmin(true); }).catch(problem => {
      if (active && [401, 403].includes(problem.status)) sessionStorage.removeItem("adminPassword");
    });
    return () => { active = false; };
  }, [page, admin]);
  return <>
    <AppHeader active={page} user={user} admin={admin} onLogout={logout} />
    {page==="dashboard" ? <AdminPage onAdminChange={setAdmin} /> : page==="products" ? <IndexPage /> :
      checkingSession ? <p className="loading-page" role="status">{t("Loading…","جاري التحميل…")}</p> :
      sessionProblem ? <main className="page"><p className="error" role="alert">{t("Could not load your account.","تعذّر تحميل الحساب.")}</p>
        <button type="button" className="secondary" onClick={loadSession}>{t("Try again","جرّب تاني")}</button></main> :
      user ? (page==="profile" ? <ProfilePage key={user.sub} user={user} onSaved={setUser} /> : <UserPage user={user} />) : <LoginPage onLogin={handleLogin} />}
  </>;
}
createRoot(document.getElementById("root")).render(<Preferences><App /></Preferences>);
