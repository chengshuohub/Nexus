"use strict";

// API client with OAuth2 bearer-token handling.
window.VpsApi = (() => {
  const TOKEN_KEY = "vps-panel-token";
  const getToken = () => localStorage.getItem(TOKEN_KEY) || "";
  const setToken = (token) => {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  };

  // Never surface raw technical errors; map everything to a friendly hint
  // in the panel language (same localStorage key as dashboard.js).
  const MSG = {
    zh: {
      wrongPassword: "密码不正确，请重试", sessionExpired: "登录已过期，请重新登录",
      registrationClosed: "注册已关闭，账号由管理员创建", forbidden: "你的账号没有权限做这个操作",
      notFound: "要找的内容不存在，可能已被删除", usernameTaken: "这个用户名已被使用，换一个试试",
      serverTaken: "名称或 IP 已被其他服务器使用",
      invalidInput: "输入有误，请检查后重试（密码至少 8 位，IP 需为有效地址）",
      tooOften: "操作太频繁，请稍后再试", serverError: "服务器开小差了，请稍后再试",
      generic: "操作没有成功，请稍后再试", offline: "连接不上服务器，请检查网络后重试"
    },
    en: {
      wrongPassword: "Incorrect password, please retry", sessionExpired: "Session expired, please log in again",
      registrationClosed: "Registration is closed; accounts are created by an admin",
      forbidden: "Your account does not have permission for this",
      notFound: "Not found; it may have been deleted", usernameTaken: "That username is taken, try another",
      serverTaken: "That name or IP is already used by another server",
      invalidInput: "Invalid input; check and retry (password at least 8 characters, IP must be valid)",
      tooOften: "Too many requests, please try again later", serverError: "Server hiccup, please try again later",
      generic: "Something went wrong, please try again later", offline: "Cannot reach the server; check your network and retry"
    }
  };
  const msg = () => MSG[localStorage.getItem("vps-panel-lang") === "en" ? "en" : "zh"];
  function errorMessage(payload, status) {
    const m = msg();
    const detail = String((payload && payload.detail) || "");
    if (status === 401 && detail.includes("totp")) return detail.includes("incorrect") ? "totp-wrong" : "totp";
    if (status === 401) return detail.includes("Incorrect") ? m.wrongPassword : m.sessionExpired;
    if (status === 403) return detail.includes("Registration") ? m.registrationClosed : m.forbidden;
    if (status === 404) return m.notFound;
    if (status === 409) return detail.includes("Username") ? m.usernameTaken : m.serverTaken;
    if (status === 422 || status === 400) return m.invalidInput;
    if (status === 429) return m.tooOften;
    if (status >= 500) return m.serverError;
    return m.generic;
  }

  async function request(path, options = {}) {
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    const token = getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    let response;
    try {
      response = await fetch(path, { ...options, headers });
    } catch (_) {
      throw new Error(msg().offline);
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
    version: () => get("/api/version"),
    backup: () => get("/api/admin/backup"),
    setupTest: (body) => send("/api/setup/test", "POST", body),
    setupDeploy: (body) => send("/api/setup/deploy", "POST", body),
    me: () => get("/api/auth/me"),
    async login(username, password, totp) {
      const body = new URLSearchParams({ username, password, grant_type: "password" });
      if (totp) body.set("totp", totp);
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
    reorderServers: (ids) => send("/api/servers/order", "PUT", { ids }),
    rotateAgentToken: (id, password) => send(`/api/servers/${encodeURIComponent(id)}/agent-token`, "POST", { password }),
    upgradeAgent: (id) => send(`/api/servers/${encodeURIComponent(id)}/agent-upgrade`, "POST", {}),
    history: (id, range) => get(`/api/servers/${encodeURIComponent(id)}/metrics/history?range=${encodeURIComponent(range)}`),
    monthlyTraffic: (id) => get(`/api/servers/${encodeURIComponent(id)}/traffic/monthly`),
    adminUsers: () => get("/api/admin/users"),
    audit: (page, pageSize, category) => {
      const q = new URLSearchParams({ page: page || 1, page_size: pageSize || 20 });
      if (category && category !== "all") q.set("category", category);
      return get("/api/admin/audit?" + q.toString());
    },
    dashboardTrend: () => get("/api/dashboard/trend?range=24h"),
    monitors: () => get("/api/monitors"),
    createMonitor: (body) => send("/api/monitors", "POST", body),
    deleteMonitor: (id) => send(`/api/monitors/${encodeURIComponent(id)}`, "DELETE"),
    pingChecks: () => get("/api/checks"),
    createPingCheck: (body) => send("/api/checks", "POST", body),
    deletePingCheck: (id) => send(`/api/checks/${encodeURIComponent(id)}`, "DELETE"),
    adminCreateUser: (username, password) => send("/api/admin/users", "POST", { username, password }),
    adminDeleteUser: (id) => send(`/api/admin/users/${id}`, "DELETE"),
    changePassword: (current, next) => send("/api/auth/password", "PUT",
      { current_password: current, new_password: next }),
    adminResetPassword: (id, next) => send(`/api/admin/users/${id}/password`, "PUT",
      { new_password: next }),
    setUserRole: (id, role) => send(`/api/admin/users/${id}/role`, "PUT", { role }),
    totpStatus: () => get("/api/auth/totp"),
    totpSetup: () => send("/api/auth/totp/setup", "POST"),
    totpEnable: (code) => send("/api/auth/totp/enable", "POST", { code }),
    totpDisable: (password) => send("/api/auth/totp", "DELETE", { password }),
    alertSettings: () => get("/api/admin/alert-settings"),
    saveAlertSettings: (body) => send("/api/admin/alert-settings", "PUT", body),
    testAlertSettings: () => send("/api/admin/alert-settings/test", "POST", {}),
    apiTokens: () => get("/api/admin/api-tokens"),
    createApiToken: (name) => send("/api/admin/api-tokens", "POST", { name }),
    revokeApiToken: (id) => send(`/api/admin/api-tokens/${id}`, "DELETE"),
    async historyCsv(id, range) {
      const headers = { Accept: "text/csv" };
      const token = getToken();
      if (token) headers.Authorization = `Bearer ${token}`;
      const response = await fetch(
        `/api/servers/${encodeURIComponent(id)}/history.csv?range=${encodeURIComponent(range)}`,
        { headers });
      if (!response.ok) throw new Error(errorMessage({}, response.status));
      return response.text();
    }
  };
})();
