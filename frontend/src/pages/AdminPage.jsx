import { useEffect, useState } from "react";
import { checkLangfuse, fetchMonitoring } from "../api.js";
import Dashboard from "../components/Dashboard.jsx";
import MonitoringOverview from "../components/MonitoringOverview.jsx";
import Icon from "../components/Icon.jsx";
import { usePrefs } from "../preferences.jsx";

export default function AdminPage({ onAdminChange }) {
  const { t, date, issue } = usePrefs();
  const [password,setPassword] = useState(() => sessionStorage.getItem("adminPassword") || "");
  const [typedPassword,setTypedPassword] = useState("");
  const [data,setData] = useState(null);
  const [error,setError] = useState(null);
  const [loading,setLoading] = useState(false);
  const [langfuseCheck,setLangfuseCheck] = useState(null);
  const [checkingLangfuse,setCheckingLangfuse] = useState(false);

  async function load(value) {
    setError(null); setLoading(true); setLangfuseCheck(null);
    try {
      setData(await fetchMonitoring(value));
      sessionStorage.setItem("adminPassword",value);
      setPassword(value); setTypedPassword(""); onAdminChange(true);
    } catch(problem) {
      setError(problem);
      if(problem.status===401 || problem.status===403) {
        setData(null); setPassword(""); onAdminChange(false);
        sessionStorage.removeItem("adminPassword");
      }
    } finally { setLoading(false); }
  }
  useEffect(() => { if(password) load(password); }, []);
  function logout() {
    sessionStorage.removeItem("adminPassword");
    setPassword(""); setData(null); setLangfuseCheck(null); setError(null); onAdminChange(false);
  }
  async function testLangfuse() {
    setCheckingLangfuse(true); setLangfuseCheck(null);
    try { setLangfuseCheck(await checkLangfuse(password)); }
    catch(problem) { setLangfuseCheck({ok:false, failure:problem}); }
    finally { setCheckingLangfuse(false); }
  }

  return <main className="page dashboard-page">
    {!data ? <form className="admin-login" onSubmit={e=>{e.preventDefault(); if(!loading) load(typedPassword);}}>
      <span className="brand-icon"><Icon name="chart" /></span>
      <h1>{t("Admin sign-in","دخول المسؤول")}</h1>
      <p>{t("Sign in to see request analytics and service health.","سجّل الدخول علشان تشوف إحصائيات الطلبات وحالة الخدمات.")}</p>
      <label>{t("Admin password","كلمة مرور المسؤول")}
        <input type="password" autoComplete="current-password" value={typedPassword} onChange={e=>setTypedPassword(e.target.value)} />
      </label>
      <button type="submit" disabled={loading || !typedPassword}>{loading ? t("Checking…","جاري التحقق…") : t("Sign in","تسجيل الدخول")}</button>
      {error && <p className="error" role="alert">{issue(error)}</p>}
    </form> : <>
      <section className="page-intro dashboard-intro">
        <div><span className="eyebrow">{t("SouqSmart monitoring","مراقبة SouqSmart")}</span>
          <h1>{t("Overview","نظرة عامة")}</h1>
          <p>{t("Last updated","آخر تحديث")}: <bdi>{date(data.generated_at,true)} UTC</bdi></p></div>
        <div className="dashboard-actions"><button type="button" onClick={()=>load(password)} disabled={loading}>
          <Icon name="refresh" size={17} />{loading ? t("Refreshing…","جاري التحديث…") : t("Refresh","تحديث")}
        </button><button type="button" className="secondary" onClick={logout} disabled={loading}>{t("Sign out of admin","خروج المسؤول")}</button></div>
      </section>
      {error && <p className="error" role="alert">{issue(error)}</p>}
      <Dashboard data={data.analytics} services={<MonitoringOverview data={data} onCheckLangfuse={testLangfuse}
        checkingLangfuse={checkingLangfuse} langfuseCheck={langfuseCheck} />} />
    </>}
  </main>;
}
