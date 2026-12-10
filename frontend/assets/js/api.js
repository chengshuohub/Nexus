"use strict";

window.VpsApi = (() => {
  function errorMessage(payload, status) {
    const detail = payload && payload.detail;
    if (typeof detail === "string" && detail) return detail;
    if (Array.isArray(detail) && detail.length) {
      return detail.map((item) => item.msg || JSON.stringify(item)).join("；");
    }
    return `请求失败 (${status})`;
  }

  async function rawRequest(path, options) {
    const response = await fetch(path, options);
    const payload = await response.json().catch(() => ({}));
    return { response, payload };
  }

  let loginPromise = null;
  function promptLogin() {
    if (!loginPromise) {
      loginPromise = (async () => {
        const password = window.prompt("面板已开启登录保护，请输入面板密码：");
        if (!password) return false;
        const { response } = await rawRequest("/api/auth/login", {
          method: "POST",
          headers: { Accept: "application/json", "Content-Type": "application/json" },
          body: JSON.stringify({ password })
        });
        return response.ok;
      })().finally(() => { loginPromise = null; });
    }
    return loginPromise;
  }

  async function request(path, options) {
    let { response, payload } = await rawRequest(path, options);
    if (response.status === 401 && path !== "/api/auth/login") {
      if (await promptLogin()) {
        ({ response, payload } = await rawRequest(path, options));
      }
    }
    if (!response.ok) throw new Error(errorMessage(payload, response.status));
    return payload;
  }

  const get = (path) => request(path, { headers: { Accept: "application/json" } });
  const send = (path, method, body) => request(path, {
    method,
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body)
  });

  return {
    get,
    send,
    summary() { return get("/api/dashboard/summary"); },
    servers() { return get("/api/servers"); },
    server(id) { return get(`/api/servers/${encodeURIComponent(id)}`); },
    createServer(body) { return send("/api/servers", "POST", body); },
    updateServer(id, body) { return send(`/api/servers/${encodeURIComponent(id)}`, "PUT", body); },
    deleteServer(id) { return send(`/api/servers/${encodeURIComponent(id)}`, "DELETE"); },
    rotateAgentToken(id) { return send(`/api/servers/${encodeURIComponent(id)}/agent-token`, "POST"); },
    history(id, range) {
      return get(`/api/servers/${encodeURIComponent(id)}/metrics/history?range=${encodeURIComponent(range)}`);
    }
  };
})();
