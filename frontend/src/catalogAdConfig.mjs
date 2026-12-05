// Public IDs only. Verification never implies approval to show ads.
export const CATALOG_AD_AFTER = 4;
export const ADSENSE_STATUS_ATTRIBUTE = "data-ad-status";

export function adsenseVerification(env) {
  const raw = String(env.ADSENSE_VERIFICATION_PUBLISHER_ID || "").trim();
  const publisherId = raw.replace(/^ca-/, "");
  if (!/^pub-\d{16}$/.test(publisherId)) return null;
  return {
    client: "ca-" + publisherId,
    adsTxt: "google.com, " + publisherId + ", DIRECT, f08c47fec0942fa0\n",
  };
}

export function catalogAdsenseConfig(env) {
  const client = String(env.VITE_ADSENSE_CLIENT_ID || "").trim();
  const slot = String(env.VITE_ADSENSE_SLOT_ID || "").trim();
  if (env.VITE_ADSENSE_ENABLED !== "true" || !/^ca-pub-\d{16}$/.test(client) || !/^\d{10}$/.test(slot)) return null;
  return {client, slot};
}

export function adVisibility(status) {
  if (status === "filled") return "filled";
  if (status === "unfilled" || status === "unfill-optimized") return "hidden";
  return "pending";
}
