"use strict";

// API client with OAuth2 bearer-token handling.
window.VpsApi = (() => {
  const TOKEN_KEY = "vps-panel-token";
  const getToken = () => localStorage.getItem(TOKEN_KEY) || "";
  const setToken = (token) => {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  };

  function errorMessage(payload, status) {
    const detail = payload && payload.detail;
    if (typeof detail === "string" && detail) return detail;
    if (Array.isArray(detail) && detail.length) {
      return detail.map((item) => item.msg || JSON.stringify(item)).join("；");
    }
    return `请求失败 (${status})`;
  }

  async function request(path, options = {}) {
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    const token = getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    const response = await fetch(path, { ...options, headers });
    const payload = await response.json().catch(() => ({}));
    if (response.status === 401 && path !== "/api/auth/token") {
      setToken("");
      window.dispatchEvent(new CustomEvent("vps-auth-expired"));
    }
    if (!response.ok) throw new Error(errorMessage(payload, response.status));
    return payload;
  }

  const get = (path) => request(path);
  const send = (path, method, body) => request(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body)
  });

  return {
    getToken,
    setToken,
    authStatus: () => get("/api/auth/status"),
    me: () => get("/api/auth/me"),
    async login(username, password) {
      const body = new URLSearchParams({ username, password, grant_type: "password" });
      const payload = await request("/api/auth/token", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body
      });
      setToken(payload.access_token);
      return payload.user;
    },
    register: (username, password) => send("/api/auth/register", "POST", { username, password }),
    summary: () => get("/api/dashboard/summary"),
    servers: () => get("/api/servers"),
    server: (id) => get(`/api/servers/${encodeURIComponent(id)}`),
    createServer: (body) => send("/api/servers", "POST", body),
    updateServer: (id, body) => send(`/api/servers/${encodeURIComponent(id)}`, "PUT", body),
    deleteServer: (id) => send(`/api/servers/${encodeURIComponent(id)}`, "DELETE"),
    rotateAgentToken: (id) => send(`/api/servers/${encodeURIComponent(id)}/agent-token`, "POST"),
    history: (id, range) => get(`/api/servers/${encodeURIComponent(id)}/metrics/history?range=${encodeURIComponent(range)}`),
    adminUsers: () => get("/api/admin/users"),
    setUserRole: (id, role) => send(`/api/admin/users/${id}/role`, "PUT", { role })
  };
})();
