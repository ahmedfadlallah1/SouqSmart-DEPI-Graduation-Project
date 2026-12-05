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

export function sendChatMessage(sessionId, message) {
  return request("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message }),
  });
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
