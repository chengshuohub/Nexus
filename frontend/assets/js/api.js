"use strict";

// API client with OAuth2 bearer-token handling.
window.VpsApi = (() => {
  const TOKEN_KEY = "vps-panel-token";
  const getToken = () => localStorage.getItem(TOKEN_KEY) || "";
  const setToken = (token) => {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  };

  // Never surface raw technical errors; map everything to a friendly hint.
  function errorMessage(payload, status) {
    const detail = String((payload && payload.detail) || "");
    if (status === 401) {
      return detail.includes("Incorrect")
        ? "密码不正确，请重试"
        : "登录已过期，请重新登录";
    }
    if (status === 403) return detail.includes("Registration")
        ? "注册已关闭，账号由管理员创建"
        : "你的账号没有权限做这个操作";
    if (status === 404) return "要找的内容不存在，可能已被删除";
    if (status === 409) {
      return detail.includes("Username")
        ? "这个用户名已被使用，换一个试试"
        : "名称或 IP 已被其他服务器使用";
    }
    if (status === 422 || status === 400) return "输入有误，请检查后重试（密码至少 8 位，IP 需为有效地址）";
    if (status === 429) return "操作太频繁，请稍后再试";
    if (status >= 500) return "服务器开小差了，请稍后再试";
    return "操作没有成功，请稍后再试";
  }

  async function request(path, options = {}) {
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    const token = getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    let response;
    try {
      response = await fetch(path, { ...options, headers });
    } catch (_) {
      throw new Error("连接不上服务器，请检查网络后重试");
    }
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
    backup: () => get("/api/admin/backup"),
    setupTest: (body) => send("/api/setup/test", "POST", body),
    setupDeploy: (body) => send("/api/setup/deploy", "POST", body),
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
    rotateAgentToken: (id, password) => send(`/api/servers/${encodeURIComponent(id)}/agent-token`, "POST", { password }),
    history: (id, range) => get(`/api/servers/${encodeURIComponent(id)}/metrics/history?range=${encodeURIComponent(range)}`),
    adminUsers: () => get("/api/admin/users"),
    audit: () => get("/api/admin/audit"),
    dashboardTrend: () => get("/api/dashboard/trend?range=24h"),
    adminCreateUser: (username, password) => send("/api/admin/users", "POST", { username, password }),
    adminDeleteUser: (id) => send(`/api/admin/users/${id}`, "DELETE"),
    changePassword: (current, next) => send("/api/auth/password", "PUT",
      { current_password: current, new_password: next }),
    adminResetPassword: (id, next) => send(`/api/admin/users/${id}/password`, "PUT",
      { new_password: next }),
    setUserRole: (id, role) => send(`/api/admin/users/${id}/role`, "PUT", { role })
  };
})();
