function resolveApiBase() {
  if (import.meta.env.VITE_API_BASE) return import.meta.env.VITE_API_BASE;
  const rawHost = (import.meta.env.VITE_API_HOST || "").trim();
  if (rawHost) {
    const cleanHost = rawHost.replace(/^https?:\/\//, "").split(":")[0];
    const fqdn = cleanHost.includes(".") ? cleanHost : `${cleanHost}.onrender.com`;
    return `https://${fqdn}/api/v1`;
  }
  return "/api/v1";
}

const API_BASE = resolveApiBase();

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
    const raw = localStorage.getItem("mp181_user");
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401) {
    clearAuthSession();
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  login: (username, password) =>
    request("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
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
