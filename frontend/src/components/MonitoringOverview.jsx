function StatusTile({ label, value, hint }) {
  const tone = ["online", "configured", "available", "enabled"].includes(value)
    ? "ok"
    : ["missing", "unavailable", "disabled"].includes(value)
      ? "warn"
      : "";
  return (
    <div className={`tile status-tile ${tone}`}>
      <span>{label}</span>
      <strong className="status-value">{value}</strong>
      {hint && <small>{hint}</small>}
    </div>
  );
}

export default function MonitoringOverview({ data, onCheckLangfuse, checkingLangfuse, langfuseCheck }) {
  const services = data.services;
  const langfuse = data.langfuse;

  return (
    <div>
      <p className="small">Snapshot: {new Date(data.generated_at).toLocaleString()}</p>

      <div className="tiles">
        <StatusTile label="API" value={services.api} />
        <StatusTile label="AI / Groq" value={services.llm} />
        <StatusTile label="Redis cache" value={services.cache} />
        <StatusTile label="Google login" value={services.google_login} />
        <StatusTile
          label="Langfuse"
          value={langfuse.enabled ? "enabled" : "disabled"}
          hint={langfuse.enabled ? "Tracing LLM calls" : "Add keys in .env"}
        />
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3>Langfuse tracing</h3>
          <span className={`pill ${langfuse.enabled ? "ok" : "warn"}`}>
            {langfuse.enabled ? "Enabled" : "Disabled"}
          </span>
        </div>
        <p className="small">{langfuse.message}</p>

        <div className="facts">
          <div><span>SDK installed</span><strong>{langfuse.sdk_installed ? "Yes" : "No"}</strong></div>
          <div><span>Public key</span><strong>{langfuse.public_key_set ? "Set" : "Missing"}</strong></div>
          <div><span>Secret key</span><strong>{langfuse.secret_key_set ? "Set" : "Missing"}</strong></div>
          <div><span>Base URL</span><strong>{langfuse.base_url}</strong></div>
        </div>

        {langfuse.enabled && (
          <div className="toolbar">
            <button className="secondary" onClick={onCheckLangfuse} disabled={checkingLangfuse}>
              {checkingLangfuse ? "Checking..." : "Test Langfuse connection"}
            </button>
            {langfuse.dashboard_url && (
              <a className="button-link" href={langfuse.dashboard_url} target="_blank" rel="noreferrer">
                Open Langfuse
              </a>
            )}
          </div>
        )}

        {langfuseCheck && (
          <p className={langfuseCheck.ok ? "check-result ok" : "check-result warn"}>
            {langfuseCheck.message}
          </p>
        )}

        {!langfuse.enabled && (
          <div className="setup-note">
            <strong>How to enable Langfuse</strong>
            <p>Create a project at <a href="https://cloud.langfuse.com" target="_blank" rel="noreferrer">cloud.langfuse.com</a>, copy the API keys into the project-root <code>.env</code>:</p>
            <pre className="code-block">{`LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_BASE_URL=https://cloud.langfuse.com`}</pre>
            <p>Restart the backend. Each chat becomes a trace linked to the signed-in user, and each Groq call becomes a child generation with token usage.</p>
          </div>
        )}
      </div>
    </div>
  );
}
