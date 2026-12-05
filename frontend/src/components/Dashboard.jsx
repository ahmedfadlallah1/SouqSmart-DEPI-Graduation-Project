import { usePrefs } from "../preferences.jsx";

export function displayQuestion(text) {
  // Keep raw logs unchanged; drop the trailing question markers used in the benchmark display.
  return (text ?? "").replace(/[?\u061f\s]+$/u,"").trimStart();
}
function BarList({ title, rows = [], labelOf }) {
  const { t,nf } = usePrefs();
  const biggest = Math.max(1,...rows.map(row=>row.count??row.total??0));
  return <section className="panel chart-panel">
    <h3>{title}</h3>
    {!rows.length && <p className="small">{t("No data yet.","مفيش بيانات لسه.")}</p>}
    {rows.map((row,index) => {
      const value = row.count??row.total??0, title = labelOf(row);
      return <details className="chart-entry" key={index}>
        <summary title={title}><bdi className="bar-label">{title}</bdi>
          <span className="bar" aria-hidden="true"><span style={{width:(value/biggest)*100+"%"}} /></span>
          <bdi className="bar-value">{nf(value)}</bdi>
        </summary><p dir="auto">{title}</p>
      </details>;
    })}
  </section>;
}
export default function Dashboard({ data:d, services }) {
  const { t,nf,date,label } = usePrefs();
  const ms = n=>n==null?"—":nf(n,{maximumFractionDigits:1})+" "+t("ms","مللي ثانية");
  const percent = n=>n==null?"—":nf(n/100,{style:"percent",maximumFractionDigits:1});
  const q = text=>displayQuestion(text) || t("No question text","السؤال من غير نص");
  const tiles = [
    [t("Chat requests","طلبات الشات"),nf(d.total_requests)],
    [t("Average response time","متوسط وقت الرد"),ms(d.avg_response_ms),t("Successful requests","الطلبات الناجحة")],
    [t("Cache hit rate","نسبة استخدام الكاش"),percent(d.cache_hit_rate_percent)],
    [t("Error rate","نسبة الأخطاء"),percent(d.error_rate_percent),nf(d.error_count)+" "+t(d.error_count===1?"error":"errors","خطأ"),d.error_count>0],
  ];
  return <>
    <section className="dashboard-kpis" aria-label={t("Key metrics","المؤشرات الرئيسية")}>{tiles.map(([title,value,hint,error]) =>
      <div className="metric-tile" key={title}><span>{title}</span><strong className={error ? "real-error" : ""}><bdi>{value}</bdi></strong>
        {hint && <small>{hint}</small>}</div>)}</section>
    {services}
    <section className="analytics-group" aria-label={t("Outbound store clicks","ضغطات الانتقال للمتجر")}>
      <p className="small">{t("Last 30 days · Clicks only, not sales or commissions.", "آخر ٣٠ يوم · ضغطات فقط، مش مبيعات أو عمولات.")}</p>
      <BarList title={t("Outbound store clicks","ضغطات الانتقال للمتجر")} rows={d.store_outbound_clicks_30d} labelOf={row=>row.name} />
    </section>
    <section className="analytics-group">
      <div className="analytics-heading"><h2>{t("Search and comparisons","البحث والمقارنات")}</h2>
        <div className="operation-pills">
          <span>{t("Searches","عمليات البحث")}: <bdi>{nf(d.search_count)}</bdi></span>
          <span>{t("Comparisons","المقارنات")}: <bdi>{nf(d.comparison_count)}</bdi></span>
          <span>{t("Follow-ups","المتابعات")}: <bdi>{nf(d.follow_up_count)}</bdi></span>
        </div>
      </div>
      <div className="analytics-grid">
        <BarList title={t("Requests per day","الطلبات حسب اليوم")} rows={d.requests_per_day} labelOf={row=>date(row.day)} />
        <BarList title={t("Most used categories","أكثر الفئات استخدامًا")} rows={d.top_categories} labelOf={row=>label(row.name)} />
        <BarList title={t("Most compared products","أكثر المنتجات مقارنة")} rows={d.most_compared_products} labelOf={row=>row.name} />
        <BarList title={t("Top successful questions","أشهر الأسئلة الناجحة")} rows={d.top_queries} labelOf={row=>q(row.name)} />
      </div>
    </section>
    <section className="panel request-log">
      <div className="panel-head"><h2>{t("Request details","تفاصيل الطلبات")}</h2><span className="small">UTC</span></div>
      {!d.recent_requests?.length ? <p className="empty-state">{t("No requests yet.","لسه مفيش طلبات.")}</p> : <div className="table-wrap">
        <table className="comparison"><thead><tr>
          {[t("Date and time","التاريخ والوقت"),t("User","المستخدم"),t("Question","السؤال"),t("Category","الفئة"),t("Latency","المدة"),t("Result","النتيجة")].map(c=><th key={c} scope="col">{c}</th>)}
        </tr></thead><tbody>{d.recent_requests.map((row,index)=><tr key={index}>
          <td><bdi>{date(row.created_at,true)}</bdi></td><td><bdi>{row.user_email || t("Anonymous","مجهول")}</bdi></td>
          <td><details className="request-question"><summary title={q(row.query_text)}><bdi>{q(row.query_text)}</bdi></summary><p dir="auto">{q(row.query_text)}</p></details></td>
          <td>{row.category ? label(row.category) : "—"}</td><td><bdi>{ms(row.response_time_ms)}</bdi></td>
          <td><span className={"status-chip "+(row.is_error?"bad":row.cache_hit?"ok":"neutral")}>{row.is_error?t("Error","خطأ"):row.cache_hit?t("Cache","الكاش"):t("Agent","المساعد")}</span></td>
        </tr>)}</tbody></table>
      </div>}
      <details className="tracing-details"><summary>{t("More analytics","إحصائيات إضافية")}</summary>
        <p>{t("Unique users","المستخدمين المختلفين")}: <bdi>{nf(d.unique_users)}</bdi> · {t("Cached average","متوسط وقت الكاش")}: <bdi>{ms(d.avg_response_ms_cached)}</bdi> · {t("Uncached average","متوسط وقت الرد بدون كاش")}: <bdi>{ms(d.avg_response_ms_uncached)}</bdi></p>
        <BarList title={t("Most active users","المستخدمين الأكثر نشاطًا")} rows={d.top_users} labelOf={row=>row.name} />
      </details>
    </section>
  </>;
}
