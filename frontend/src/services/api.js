function resolveApiBase() {
  const explicitBase = (import.meta.env.VITE_API_BASE || "").trim();
  if (explicitBase) return explicitBase.replace(/\/+$/, "");

  const rawHost = (import.meta.env.VITE_API_HOST || "").trim();
  if (rawHost) {
    const cleanHost = rawHost.replace(/^https?:\/\//, "").split("/")[0].split(":")[0];
    if (cleanHost) {
      const fqdn = cleanHost.includes(".") ? cleanHost : `${cleanHost}.onrender.com`;
      return `https://${fqdn}/api/v1`;
    }
  }
  return "/api/v1";
}

const API_BASE = resolveApiBase();

export function getApiBase() {
  return API_BASE;
}

function getToken() {
  return localStorage.getItem("mp181_token") || "";
}

export function setAuthSession(token, user) {
  localStorage.setItem("mp181_token", token);
  localStorage.setItem("mp181_user", JSON.stringify(user));
}

export function clearAuthSession() {
  localStorage.removeItem("mp181_token");
  localStorage.removeItem("mp181_user");
}

export function getSavedUser() {
  try {
    if (!getToken()) {
      localStorage.removeItem("mp181_user");
      return null;
    }
    const raw = localStorage.getItem("mp181_user");
    return raw ? JSON.parse(raw) : null;
  } catch {
    clearAuthSession();
    return null;
  }
}

function createApiError(message, status = 0) {
  const err = new Error(message);
  err.status = status;
  return err;
}

function extractErrorMessage(res, data) {
  if (Array.isArray(data?.detail)) {
    const msgs = data.detail.map((item) => item?.msg || JSON.stringify(item)).filter(Boolean);
    if (msgs.length) return msgs.join("; ");
  }
  if (typeof data?.detail === "string" && data.detail.trim()) {
    return data.detail;
  }
  if (res.status === 502 || res.status === 503 || res.status === 504) {
    return `Backend service is starting up or temporarily unavailable (HTTP ${res.status}). If hosted on Render free tier, please wait 30–60s and retry.`;
  }
  if (res.status === 500 && API_BASE === "/api/v1") {
    return "Cannot reach the backend API via local proxy (HTTP 500). Ensure the FastAPI server is running on port 8000.";
  }
  return `Request failed (HTTP ${res.status})`;
}

async function request(path, options = {}) {
  const { timeoutMs = 30000, ...fetchOptions } = options;
  const token = getToken();
  const headers = {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(fetchOptions.headers || {}),
  };

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...fetchOptions,
      headers,
      signal: controller.signal,
    });
  } catch (err) {
    if (err?.name === "AbortError") {
      throw createApiError(
        `Request timed out reaching the backend API (${API_BASE}). If hosted on Render free tier, the server may be waking up — please retry.`,
        0
      );
    }
    throw createApiError(
      `Unable to reach the backend API (${API_BASE}). Verify the backend server is running and CORS/network access is allowed.`,
      0
    );
  } finally {
    clearTimeout(timer);
  }

  if (res.status === 401) {
    clearAuthSession();
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw createApiError(extractErrorMessage(res, data), res.status);
  }
  return data;
}

async function loginWithRetry(username, password) {
  const payload = {
    method: "POST",
    body: JSON.stringify({ username: username.trim(), password }),
    timeoutMs: 45000,
  };
  try {
    return await request("/auth/login", payload);
  } catch (err) {
    if (err?.status === 502 || err?.status === 503 || err?.status === 504) {
      await new Promise((resolve) => setTimeout(resolve, 2500));
      return request("/auth/login", payload);
    }
    throw err;
  }
}

export const api = {
  health: () => request("/health", { timeoutMs: 25000 }),
  login: (username, password) => loginWithRetry(username, password),
  getOverview: () => request("/dashboard/overview"),
  getGrievances: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/grievances${qs ? `?${qs}` : ""}`);
  },
  analyzeGrievance: (payload) =>
    request("/grievances/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getDuplicates: () => request("/duplicates"),
  getClusters: () => request("/clusters"),
  getHotspots: () => request("/hotspots"),
  getAlerts: () => request("/alerts"),
  getRecommendations: () => request("/recommendations"),
  submitFeedback: (payload) =>
    request("/feedback", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getInterventions: () => request("/interventions"),
  createIntervention: (payload) =>
    request("/interventions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getAuditLogs: (limit = 100) => request(`/audit-logs?limit=${limit}`),
  rerunPipeline: () => request("/pipeline/rerun", { method: "POST" }),
};
