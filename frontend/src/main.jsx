import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { clearSessionToken, fetchCurrentUser, getSessionToken } from "./api.js";
import IndexPage from "./pages/IndexPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import UserPage from "./pages/UserPage.jsx";
import AdminPage from "./pages/AdminPage.jsx";
import "./styles/app.css";

function App() {
  const [hash, setHash] = useState(window.location.hash);
  const [user, setUser] = useState(null);
  const [checkingSession, setCheckingSession] = useState(Boolean(getSessionToken()));

  useEffect(() => {
    const onChange = () => setHash(window.location.hash);
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  useEffect(() => {
    if (!getSessionToken()) return;
    fetchCurrentUser()
      .then(setUser)
      .catch(() => clearSessionToken())
      .finally(() => setCheckingSession(false));
  }, []);

  const handleLogin = useCallback((signedInUser) => {
    setUser(signedInUser);
    window.location.hash = "#/chat";
  }, []);

  const logout = useCallback(() => {
    clearSessionToken();
    setUser(null);
    window.location.hash = "#/";
  }, []);

  if (hash === "#/admin" || hash === "#/monitoring") return <AdminPage />;
  if (hash === "#/chat") {
    if (checkingSession) return <p className="loading-page">Loading...</p>;
    return user ? <UserPage user={user} onLogout={logout} /> : <LoginPage onLogin={handleLogin} />;
  }
  if (hash === "#/login") return user ? <UserPage user={user} onLogout={logout} /> : <LoginPage onLogin={handleLogin} />;
  return <IndexPage />;
}

createRoot(document.getElementById("root")).render(<App />);
