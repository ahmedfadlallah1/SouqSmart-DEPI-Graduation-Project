import { usePrefs } from "../preferences.jsx";

export default function MonitoringOverview({ data, onCheckLangfuse, checkingLangfuse, langfuseCheck }) {
  const { t, label, issue, date } = usePrefs();
  const { services,langfuse } = data;
  const status = !langfuse.enabled ? "disabled" : langfuseCheck?.ok ? "connected" :
    langfuseCheck || langfuse.last_error ? "checkFailed" : !langfuse.sdk_installed ? "unavailable" : "configured";
  const entries = [
    ["API",services.api], ["Groq",services.llm], ["Redis",services.cache],
    [t("Google sign-in","الدخول بجوجل"),services.google_login],
    [t("Langfuse · Request tracing","Langfuse · تتبّع الطلبات"),status]
  ];
  const tone = key => ["online","available","connected"].includes(key) ? "ok" :
    key === "checkFailed" ? "bad" : ["missing","unavailable"].includes(key) ? "warn" : "neutral";
  return <section className="panel services-panel">
    <div className="panel-head"><h2>{t("Service status","حالة الخدمات")}</h2>
      <span className="small">{t("From the latest backend snapshot","من آخر تحديث للباك إند")}</span></div>
    <ul className="service-list">{entries.map(([name,state]) => <li key={name}><strong>{name}</strong>
      <span className={"status-chip "+tone(state)}>{label(state)}</span></li>)}</ul>
    <details className="tracing-details">
      <summary>{t("Langfuse tracing settings","إعدادات تتبّع Langfuse")}</summary>
      <p className="small">{t("Tracing settings are separate from the website language.","إعدادات التتبّع منفصلة عن لغة الموقع.")}</p>
      <dl className="tracing-facts">
        <div><dt>{t("SDK installed","مكتبة التتبّع مثبّتة")}</dt><dd>{label(langfuse.sdk_installed ? "Yes" : "No")}</dd></div>
        <div><dt>{t("Public key","المفتاح العام")}</dt><dd>{label(langfuse.public_key_set ? "configured" : "missing")}</dd></div>
        <div><dt>{t("Secret key","المفتاح السرّي")}</dt><dd>{label(langfuse.secret_key_set ? "configured" : "missing")}</dd></div>
      </dl>
      {!langfuse.enabled && <div className="setup-note">
        <strong>{t("How to enable Langfuse","طريقة تفعيل Langfuse")}</strong>
        <p>{t("Put the two project keys in the backend environment and restart it. Enabling tracing can send chat activity to Langfuse.","ضيف مفتاحَي المشروع في إعدادات الباك إند وأعد تشغيله. تفعيل التتبّع ممكن يرسل نشاط المحادثات إلى Langfuse.")}</p>
        <pre className="code-block" dir="ltr">LANGFUSE_PUBLIC_KEY=…{"\n"}LANGFUSE_SECRET_KEY=…</pre>
      </div>}
      {langfuse.enabled && <button type="button" className="secondary" onClick={onCheckLangfuse} disabled={checkingLangfuse || !langfuse.sdk_installed}>
        {checkingLangfuse ? t("Checking…","جاري الفحص…") : t("Test Langfuse connection","اختبر اتصال Langfuse")}
      </button>}
      {langfuse.last_error && !langfuseCheck && <p className="error">{t("The backend reported a Langfuse error.","الباك إند سجّل خطأ في Langfuse.")}</p>}
      {langfuseCheck && <p className={"check-result "+(langfuseCheck.ok ? "ok" : "bad")} role="status">
        {langfuseCheck.failure ? issue(langfuseCheck.failure) : langfuseCheck.ok ?
          t("Connection test passed.","فحص الاتصال نجح.") : t("Connection test failed.","فحص الاتصال لم ينجح.")}
        {langfuseCheck.checked_at && <> · <bdi>{date(langfuseCheck.checked_at,true)} UTC</bdi></>}
      </p>}
    </details>
  </section>;
}
