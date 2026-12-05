import { readChatStream } from "./chatProgress.mjs";

// Same-origin API calls use the server-managed HttpOnly account cookie.
const API_URL = import.meta.env.VITE_API_URL || "";
const BASE = `${API_URL}/api/v1`;
async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  let response;
  try {
    response = await fetch(`${BASE}${path}`, { credentials: "include", ...options, headers });
  } catch {
    throw new Error("Cannot reach the server. Is the backend running?");
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(typeof data.detail === "string" ? data.detail : "Something went wrong.");
    error.status = response.status;
    throw error;
  }
  return data;
}

export const fetchAuthConfig = () => request("/auth/config", { signal: AbortSignal.timeout(8000), cache: "no-store" });
export const signOut = () => request("/auth/logout", { method: "POST", signal: AbortSignal.timeout(8000) });

export function signInWithGoogle(credential) {
  return request("/auth/google", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ credential }),
    signal: AbortSignal.timeout(12000),
  });
}

export function fetchCurrentUser() {
  return request("/auth/me", { signal: AbortSignal.timeout(8000), cache: "no-store" });
}

export function saveProfile(profile) {
  return request("/auth/me", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(profile),
  });
}

export async function sendChatMessage(sessionId, message, onProgress) {
  const options = {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message }),
    signal: AbortSignal.timeout(120000),
  };
  if (!onProgress || typeof ReadableStream === "undefined") return request("/chat", options);
  let response;
  try {
    response = await fetch(`${BASE}/chat/stream`, {...options, credentials: "include",
      headers: {...options.headers, Accept: "text/event-stream"},
    });
  } catch {
    throw new Error("Cannot reach the server. Is the backend running?");
  }
  // Older backend: a missing route did not process the turn.
  if (response.status === 404 || response.status === 405) return request("/chat", options);
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(typeof error.detail === "string" ? error.detail : "Something went wrong.");
  }
  if (!response.body || !response.headers.get("Content-Type")?.includes("text/event-stream"))
    throw new Error("The response was interrupted. Reopen the chat to check whether it was saved.");
  return readChatStream(response.body, onProgress);
}

export function fetchChatHistory(sessionId) {
  return request(`/chat/${encodeURIComponent(sessionId)}`);
}

export const fetchChatSessions = () => request("/chat/sessions");
export const importChatSessions = items => request("/chat/sessions/import", {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({items}),
});
export const updateChatSession = (id, changes) => request("/chat/sessions/" + encodeURIComponent(id), {
  method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(changes),
});
export const deleteChatSession = id => request("/chat/sessions/" + encodeURIComponent(id), {method:"DELETE"});

export function fetchProducts() {
  return request("/products");
}

export function fetchAnalytics(adminPassword) {
  return request("/analytics", { headers: { "X-Admin-Password": adminPassword } });
}

export function fetchMonitoring(adminPassword) {
  return request("/monitoring", { headers: { "X-Admin-Password": adminPassword } });
}

export function checkLangfuse(adminPassword) {
  return request("/monitoring/langfuse/check", {
    headers: { "X-Admin-Password": adminPassword },
  });
}

function shopRequest(path, method = "GET", body) {
  return request("/shop" + path, {
    method,
    signal: AbortSignal.timeout(12000),
    ...(body === undefined ? {} : {
      headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    }),
  });
}
export const shopGetWishlist = () => shopRequest("/wishlist");
export const shopSetWishlist = (id, saved) => shopRequest("/wishlist/" + encodeURIComponent(id), "PUT", {saved});
export const shopGetCart = () => shopRequest("/cart");
export const shopAddCart = items => shopRequest("/cart/add", "POST", {items});
export const shopSetCart = (id, quantity) => shopRequest("/cart/" + encodeURIComponent(id), "PUT", {quantity});
export const shopConfirmOrder = (idempotency_key, cart_revision) => shopRequest("/orders", "POST", {idempotency_key, cart_revision});
export const shopListOrders = () => shopRequest("/orders");
export const shopGetOrder = id => shopRequest("/orders/" + encodeURIComponent(id));

export const fetchOfferLinks = signal => request("/store-offers/links", { signal, credentials: "omit" });
export async function recordOfferClick(click) {
  // Best effort only: the browser follows the anchor's actual merchant URL independently.
  await fetch(`${BASE}/store-offers/clicks`, {
    method: "POST", keepalive: true, credentials: "omit",
    headers: { "Content-Type": "application/json" }, body: JSON.stringify(click),
  });
}

export const fetchProductDetails = (id, signal) => request("/products/" + encodeURIComponent(id), { signal });

// All price screens share one lightweight checkpoint; the ordinary catalog does
// not poll once it learns that no merchant is configured.
const priceWatchers = new Set();
let priceRevision;
let priceTimer;
let priceRequest;
let priceConfigured;
let priceGeneration = 0;
async function checkRetailerPrices() {
  if (!priceWatchers.size || document.hidden || priceRequest) return;
  const generation = priceGeneration;
  const controller = new AbortController();
  priceRequest = controller;
  const timeout = window.setTimeout(() => controller.abort(), 6000);
  try {
    const data = await request("/retailer-prices/status", {
      signal: controller.signal, cache: "no-store", credentials: "omit",
    });
    if (generation !== priceGeneration) return;
    priceConfigured = data.configured === true;
    if (priceConfigured && data.revision && data.revision !== priceRevision) {
      priceRevision = data.revision;
      for (const callback of [...priceWatchers]) callback();
    }
  } catch {
    // Do not change or mark a price as freshly checked when the feed is down.
  } finally {
    clearTimeout(timeout);
    if (priceRequest === controller) priceRequest = null;
    if (generation === priceGeneration && priceWatchers.size && priceConfigured !== false) {
      clearTimeout(priceTimer);
      priceTimer = window.setTimeout(checkRetailerPrices, 60000);
    }
  }
}

export function subscribeRetailerPrices(callback) {
  priceWatchers.add(callback);
  if (priceWatchers.size === 1) {
    priceRevision = undefined;
    priceConfigured = undefined;
    void checkRetailerPrices();
    document.addEventListener("visibilitychange", checkRetailerPrices);
  }
  return () => {
    priceWatchers.delete(callback);
    if (!priceWatchers.size) {
      priceGeneration++;
      priceRequest?.abort();
      priceRequest = null;
      clearTimeout(priceTimer);
      document.removeEventListener("visibilitychange", checkRetailerPrices);
    }
  };
}
