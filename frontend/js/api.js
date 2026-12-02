// Работа с API: токены, авто-обновление access токена, текущий пользователь.

const BASE = "/api";

// localStorage может быть недоступен (приватный режим) — оборачиваем в try
const storage = {
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch { /* ignore */ } },
  remove(key) { try { localStorage.removeItem(key); } catch { /* ignore */ } },
};

export const state = { user: null };

export const tokens = {
  get access() { return storage.get("access_token"); },
  get refresh() { return storage.get("refresh_token"); },
  save({ access_token, refresh_token }) {
    storage.set("access_token", access_token);
    storage.set("refresh_token", refresh_token);
  },
  clear() {
    storage.remove("access_token");
    storage.remove("refresh_token");
  },
};

// Если несколько запросов одновременно получили 401 — обновляем токен один раз
let refreshPromise = null;

function refreshTokens() {
  if (!tokens.refresh) return Promise.resolve(false);
  if (!refreshPromise) {
    refreshPromise = fetch(BASE + "/auth/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: tokens.refresh }),
    })
      .then(async (res) => {
        if (!res.ok) { tokens.clear(); return false; }
        tokens.save(await res.json());
        return true;
      })
      .catch(() => false)
      .finally(() => { refreshPromise = null; });
  }
  return refreshPromise;
}

function errorMessage(data, status) {
  const detail = data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((e) => {
      const field = e.loc?.[e.loc.length - 1];
      return (field && field !== "body" ? field + ": " : "") + e.msg;
    }).join("; ");
  }
  return `Ошибка сервера (${status})`;
}

/**
 * Универсальный запрос к API.
 *   api("/hotels", { query: { city: "Ташкент" } })
 *   api("/bookings", { method: "POST", body: {...} })
 */
export async function api(path, { method = "GET", body, query } = {}, canRetry = true) {
  let url = BASE + path;
  if (query) {
    const params = new URLSearchParams(
      Object.entries(query).filter(([, v]) => v !== undefined && v !== null && v !== "")
    );
    if (params.toString()) url += "?" + params;
  }

  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (tokens.access) headers.Authorization = "Bearer " + tokens.access;

  const res = await fetch(url, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  // Access токен истёк — пробуем обновить и повторить запрос
  if (res.status === 401 && canRetry && tokens.refresh && !path.startsWith("/auth/")) {
    if (await refreshTokens()) return api(path, { method, body, query }, false);
    state.user = null;
  }

  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(errorMessage(data, res.status));
  return data;
}

// ---------- Авторизация ----------

export async function loadUser() {
  if (!tokens.access && !tokens.refresh) { state.user = null; return null; }
  try {
    state.user = await api("/users/me");
  } catch {
    state.user = null;
    tokens.clear();
  }
  return state.user;
}

export async function login(email, password) {
  const result = await api("/auth/login", { method: "POST", body: { email, password } });
  tokens.save(result);
  return loadUser();
}

export async function logout() {
  try {
    await api("/auth/logout", { method: "POST", body: { refresh_token: tokens.refresh || "" } });
  } catch { /* токен мог уже истечь — не страшно */ }
  tokens.clear();
  state.user = null;
}

export const hasRole = (...roles) => !!state.user && roles.includes(state.user.role);
