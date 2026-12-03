function Tile({ label, value }) {
  return (
    <div className="tile">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

// A list where every row has a bar as wide as its share of the biggest value.
function BarList({ title, rows, labelKey }) {
  const valueOf = (row) => row.count ?? row.total;
  const biggest = Math.max(1, ...rows.map(valueOf));
  return (
    <div className="panel">
      <h3>{title}</h3>
      {rows.length === 0 && <p className="small">No data yet.</p>}
      {rows.map((row) => (
        <div className="bar-row" key={row[labelKey]}>
          <span className="bar-label">{row[labelKey]}</span>
          <div className="bar"><div style={{ width: `${(valueOf(row) / biggest) * 100}%` }} /></div>
          <span className="bar-value">{valueOf(row)}</span>
        </div>
      ))}
    </div>
  );
}

const showMs = (value) => (value === null ? "-" : `${value} ms`);

function displayQuestion(text) {
  // The cache benchmark adds trailing punctuation. Keep the logged text intact.
  return (text ?? "").replace(/[?\u061f\s]+$/u, "").trimStart() || "No question text";
}

export default function Dashboard({ data }) {
  return (
    <div>
      <div className="tiles">
        <Tile label="Chat requests" value={data.total_requests} />
        <Tile label="Catalog searches" value={data.search_count ?? 0} />
        <Tile label="Explicit comparisons" value={data.comparison_count ?? 0} />
        <Tile label="Follow-ups" value={data.follow_up_count ?? 0} />
        <Tile label="Unique users" value={data.unique_users} />
        <Tile label="Cache hit rate" value={`${data.cache_hit_rate_percent}%`} />
        <Tile label="Avg time (cached)" value={showMs(data.avg_response_ms_cached)} />
        <Tile label="Avg time (not cached)" value={showMs(data.avg_response_ms_uncached)} />
        <Tile label="Errors" value={data.error_count} />
        <Tile label="Error rate" value={`${data.error_rate_percent}%`} />
        <Tile label="Avg time (all)" value={showMs(data.avg_response_ms)} />
      </div>

      <div className="panels">
        <BarList title="Chat requests per day" rows={data.requests_per_day} labelKey="day" />
        <BarList title="Top categories" rows={data.top_categories} labelKey="name" />
        <BarList title="Top successful messages" rows={data.top_queries} labelKey="name" />
        <BarList title="Most compared products" rows={data.most_compared_products} labelKey="name" />
        <BarList title="Most active users" rows={data.top_users || []} labelKey="name" />
      </div>

      <div className="panel">
        <h3>Request log</h3>
        {data.recent_requests.length === 0 && <p className="small">No requests yet.</p>}
        {data.recent_requests.length > 0 && (
          <div className="table-wrap">
            <table className="comparison">
              <thead>
                <tr><th>Time (UTC)</th><th>User</th><th>Question</th><th>Category</th><th>Time</th><th>Result</th></tr>
              </thead>
              <tbody>
                {data.recent_requests.map((row, index) => (
                  <tr key={index}>
                    <td>{row.created_at}</td>
                    <td>{row.user_email || "anonymous"}</td>
                    <td dir="auto">{displayQuestion(row.query_text)}</td>
                    <td>{row.category ?? "-"}</td>
                    <td>{row.response_time_ms} ms</td>
                    <td>{row.is_error ? "Error" : row.cache_hit ? "Cache" : "Agent"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
