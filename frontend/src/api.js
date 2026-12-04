// Centralize API calls and attach the signed-in shopper token where required.
const API_URL = import.meta.env.VITE_API_URL || "";
const BASE = `${API_URL}/api/v1`;
const TOKEN_KEY = "souqsmartSessionToken";

export function getSessionToken() {
  return sessionStorage.getItem(TOKEN_KEY) || "";
}

export function saveSessionToken(token) {
  sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearSessionToken() {
  sessionStorage.removeItem(TOKEN_KEY);
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = getSessionToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  let response;
  try {
    response = await fetch(`${BASE}${path}`, { ...options, headers });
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

export function signInWithGoogle(credential) {
  return request("/auth/google", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ credential }),
  });
}

export function fetchCurrentUser() {
  return request("/auth/me");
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
