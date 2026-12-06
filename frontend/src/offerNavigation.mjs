const temporarilyUnreachable = new Set([
  // Exact listing only. Both the product and store homepage timed out on 2026-12-06.
  "https://safqa.net/en/apple-macbook-air-13-6-m2-256gb-2022-mlxw3ua-a-space-gray/",
]);

export function safeOfferHref(raw) {
  if (typeof raw !== "string" || !raw.startsWith("https://") || /[\s\\]/.test(raw)) return false;
  try {
    const url = new URL(raw);
    return !!url.hostname && !url.username && !url.password && (!url.port || url.port === "443");
  } catch { return false; }
}

export function hasObservedOfferTimeout(url) {
  return temporarilyUnreachable.has(url);
}

export function modelSearchHref(model, variant) {
  if (typeof model !== "string" || !model.trim()) return null;
  const parts = [model, variant].filter(value => typeof value === "string" && value.trim());
  // Search only public product/variant metadata. Never include the customer's message or the offer URL.
  const search = new URL("https://www.google.com/search");
  search.search = new URLSearchParams({q: parts.join(" ").replace(/\s+/g, " ").trim().slice(0, 180) + " Egypt"});
  return search.href;
}
