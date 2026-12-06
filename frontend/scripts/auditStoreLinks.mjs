// Operator-only: bounded checks of canonical links from the trusted SouqSmart deployment.
const site = "https://souqsmart-demo-af.spaincentral.cloudapp.azure.com";
const api = await fetch(site + "/api/v1/store-offers/links", {signal:AbortSignal.timeout(10000)});
if (!api.ok) throw new Error("Could not load canonical offers: " + api.status);
const rows = await api.json();
if (!Array.isArray(rows)) throw new Error("Unexpected catalog response");
const unique = new Map();
for (const row of rows) if (typeof row.canonical_url === "string" && !unique.has(row.canonical_url)) unique.set(row.canonical_url, row);
async function check(row) {
  const url = new URL(row.canonical_url);
  // Do not follow redirects, hit partner tracking URLs or treat bot blocks as dead links.
  if (url.protocol !== "https:" || url.username || url.password || url.port || !url.hostname.includes(".")
    || !/[a-z]$/i.test(url.hostname) || url.hostname.endsWith(".local") || url.hostname.endsWith(".internal"))
    return {state:"skipped"};
  try {
    const reply = await fetch(url, {redirect:"manual", signal:AbortSignal.timeout(8000)});
    const status = reply.status;
    reply.body?.cancel().catch(() => {});
    if (status >= 200 && status < 300) {
      const type = reply.headers.get("content-type") || "";
      return {state:type.includes("text/html") ? "html-response" : "not-html", status};
    }
    if (status >= 300 && status < 400) return {state:"redirect-review", status};
    if (status === 404 || status === 410) return {state:"missing-review", status};
    if (status === 401 || status === 403 || status === 429) return {state:"access-review", status};
    return {state:"http-review", status};
  } catch (error) {
    return {state:error.name === "TimeoutError" ? "timeout" : "network-error"};
  }
}
const work = [...unique.values()];
const results = [];
let offset = 0;
await Promise.all(Array.from({length:4}, async () => {
  while (offset < work.length) {
    const row = work[offset++];
    results.push({product_id:row.product_id, url: row.canonical_url, ...await check(row)});
  }
}));
results.sort((a,b) => a.product_id - b.product_id);
const counts = results.reduce((out,result) => ({...out, [result.state]:(out[result.state] || 0) + 1}), {});
console.log(JSON.stringify({checked_at:new Date().toISOString(), total:results.length, counts, results}, null, 2));
