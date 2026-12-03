import { useEffect, useState } from "react";
import { checkLangfuse, fetchMonitoring } from "../api.js";
import AppHeader from "../components/AppHeader.jsx";
import Dashboard from "../components/Dashboard.jsx";
import MonitoringOverview from "../components/MonitoringOverview.jsx";

export default function AdminPage() {
  // The password is kept only for this browser tab (sessionStorage), never in the code.
  const [password, setPassword] = useState(sessionStorage.getItem("adminPassword") || "");
  const [typedPassword, setTypedPassword] = useState("");
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [langfuseCheck, setLangfuseCheck] = useState(null);
  const [checkingLangfuse, setCheckingLangfuse] = useState(false);

  async function load(passwordToUse) {
    setError("");
    setLangfuseCheck(null);
    try {
      setData(await fetchMonitoring(passwordToUse));
      sessionStorage.setItem("adminPassword", passwordToUse);
      setPassword(passwordToUse);
    } catch (problem) {
      setData(null);
      setPassword("");
      sessionStorage.removeItem("adminPassword");
      setError(problem.message);
    }
  }

  useEffect(() => {
    if (password) load(password);
  }, []);

  function logout() {
    sessionStorage.removeItem("adminPassword");
    setPassword("");
    setData(null);
    setLangfuseCheck(null);
  }

  async function testLangfuse() {
    setCheckingLangfuse(true);
    setLangfuseCheck(null);
    try {
      setLangfuseCheck(await checkLangfuse(password));
    } catch (problem) {
      setLangfuseCheck({ ok: false, message: problem.message });
    } finally {
      setCheckingLangfuse(false);
    }
  }

  return (
    <div className="page wide">
      <AppHeader active="dashboard" title="SouqSmart Monitoring" subtitle="Requests, errors, latency and Langfuse traces" />

      {!data && (
        <form className="login" onSubmit={(event) => { event.preventDefault(); load(typedPassword); }}>
          <h2>Admin login</h2>
          <input
            type="password"
            value={typedPassword}
            onChange={(event) => setTypedPassword(event.target.value)}
            placeholder="Admin password"
          />
          <button type="submit" disabled={!typedPassword}>Log in</button>
          {error && <p className="error">{error}</p>}
        </form>
      )}

      {data && (
        <>
          <div className="toolbar">
            <button onClick={() => load(password)}>Refresh</button>
            <button className="secondary" onClick={logout}>Log out</button>
          </div>
          <MonitoringOverview
            data={data}
            onCheckLangfuse={testLangfuse}
            checkingLangfuse={checkingLangfuse}
            langfuseCheck={langfuseCheck}
          />
          <Dashboard data={data.analytics} />
        </>
      )}
    </div>
  );
}
