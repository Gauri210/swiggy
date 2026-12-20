// Thin wrapper around the FastAPI backend. The built app is served by FastAPI
// itself, so requests are same-origin ("/api/..."). In `npm run dev`, Vite
// proxies /api to the backend (see vite.config.js). Set VITE_API_URL only if
// you deliberately host the API on a different origin.
const BASE = import.meta.env.VITE_API_URL || "";

async function req(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${path} failed: ${res.status} ${body}`);
  }
  return res.json();
}

export const api = {
  meta: () => req("/api/meta"),
  search: (meal, { q = "", diet = "all" } = {}) => {
    const params = new URLSearchParams({ meal });
    if (q.trim()) params.set("q", q.trim());
    if (diet && diet !== "all") params.set("diet", diet);
    return req(`/api/search?${params.toString()}`);
  },
  recommend: (weeklyBudget, skippedSlots, useLiveData = true, diet = "all") =>
    req("/api/recommend", {
      method: "POST",
      body: JSON.stringify({
        weekly_budget: weeklyBudget,
        skipped_slots: skippedSlots,
        use_live_data: useLiveData,
        diet,
      }),
    }),
  cart: (slots, pickupPointId) =>
    req("/api/cart", {
      method: "POST",
      body: JSON.stringify({ slots, pickup_point_id: pickupPointId }),
    }),
  chat: (messages) =>
    req("/api/chat", {
      method: "POST",
      body: JSON.stringify({ messages }),
    }),
};
