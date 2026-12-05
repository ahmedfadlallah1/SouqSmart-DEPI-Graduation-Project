import registry from "./merchantRegistry.json" with { type: "json" };

function key(name) {
  return name.normalize("NFKC").toLowerCase()
    .replace(/[\p{M}\u061c\u0640\u200e\u200f\u202a-\u202e\u2066-\u2069]/gu, "")
    .replace(/[أإآٱ]/gu, "ا").replace(/ى/gu, "ي")
    .replace(/[\s.()\u2010-\u2015_-]+/gu, "");
}

const aliases = new Map();
const hosts = new Map();
for (const entry of registry) {
  for (const alias of [...entry.aliases, ...entry.hosts]) aliases.set(key(alias), entry);
  for (const host of entry.hosts) hosts.set(host, entry);
}

function linkHost(link) {
  if (typeof link !== "string" || !link.startsWith("https://") || /[\s\\]/.test(link)) return "";
  try {
    const v = new URL(link);
    if (v.protocol !== "https:" || v.username || v.password || v.port) return "";
    return v.hostname.replace(/^www\./, "");
  } catch {
    return "";
  }
}

export function merchantBrand(store, link) {
  // The storefront is not the individual seller on a marketplace.
  const label = typeof store === "string" ? store.split(" · ")[0] : "";
  const named = aliases.get(key(label));
  const direct = hosts.get(linkHost(link));
  // Don't show a different retailer's badge when trusted signals disagree.
  if (named && direct && named !== direct) return null;
  return named || direct || null;
}

export function merchantMark(store, link) {
  return merchantBrand(store, link)?.asset ?? null;
}
