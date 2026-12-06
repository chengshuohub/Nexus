"use strict";

window.VpsApi = {
  async get(path) {
    const response = await fetch(path, { headers: { Accept: "application/json" } });
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.detail || `请求失败 (${response.status})`);
    }
    return response.json();
  },
  async send(path, method, body) {
    const response = await fetch(path, {
      method,
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(payload.detail || `请求失败 (${response.status})`);
    return payload;
  },
  summary() { return this.get("/api/dashboard/summary"); },
  servers() { return this.get("/api/servers"); },
  server(id) { return this.get(`/api/servers/${encodeURIComponent(id)}`); },
  createServer(body) { return this.send("/api/servers", "POST", body); },
  issueAgentToken(id) { return this.send(`/api/servers/${encodeURIComponent(id)}/agent-token`, "POST", {}); },
  updateServer(id, body) { return this.send(`/api/servers/${encodeURIComponent(id)}`, "PUT", body); },
  deleteServer(id) {
    return fetch(`/api/servers/${encodeURIComponent(id)}`, { method: "DELETE", headers: { Accept: "application/json" } })
      .then(async (response) => {
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(payload.detail || `请求失败 (${response.status})`);
        return payload;
      });
  },
  history(id, range) {
    return this.get(`/api/servers/${encodeURIComponent(id)}/metrics/history?range=${encodeURIComponent(range)}`);
  }
};
