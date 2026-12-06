"use strict";

(() => {
  const rows = document.getElementById("server-rows");
  const search = document.getElementById("server-search");
  const refreshButton = document.getElementById("refresh-button");
  const statusFilter = document.getElementById("status-filter");
  const regionFilter = document.getElementById("region-filter");
  const pageSizeSelect = document.getElementById("page-size");
  const formDialog = document.getElementById("server-form-dialog");
  const serverForm = document.getElementById("server-form");
  const deleteDialog = document.getElementById("delete-dialog");
  const dialog = document.getElementById("server-dialog");
  const agentDialog = document.getElementById("agent-dialog");
  let servers = [];
  let currentPage = 1;

  const escapeHtml = (value) => String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[char]));
  const clampPercent = (value) => Math.max(0, Math.min(100, Number(value) || 0));
  const percent = (value) => `${clampPercent(value).toFixed(1)}%`;
  const progressWidth = (value) => `${clampPercent(value)}%`;
  const statusText = (status) => ({ online: "在线", offline: "离线", unknown: "未知" }[status] || "未知");
  const statusClass = (status) => (["online", "offline", "unknown"].includes(status) ? status : "unknown");

  function metricCell(used, total, unit, label) {
    const ratio = total > 0 ? Math.min(100, (used / total) * 100) : 0;
    const color = ratio >= 90 ? "danger" : ratio >= 75 ? "warn" : "";
    return `<div class="metric-cell"><div class="metric-line"><span>${percent(ratio)}</span><span>${used.toFixed(1)} / ${total.toFixed(1)} ${unit}</span></div><div class="meter-track" aria-label="${label} ${percent(ratio)}"><span class="${color}" style="width:${progressWidth(ratio)}"></span></div></div>`;
  }

  function renderRows() {
    const query = search.value.trim().toLowerCase();
    const visible = servers.filter((server) => {
      const matchesQuery = [server.name, server.host].join(" ").toLowerCase().includes(query);
      const matchesStatus = statusFilter.value === "all" || server.status === statusFilter.value;
      const matchesRegion = regionFilter.value === "all" || server.region === regionFilter.value;
      return matchesQuery && matchesStatus && matchesRegion;
    });
    const pageSize = Number(pageSizeSelect.value) || 10;
    const pageCount = Math.max(1, Math.ceil(visible.length / pageSize));
    currentPage = Math.min(currentPage, pageCount);
    const first = (currentPage - 1) * pageSize;
    const pageServers = visible.slice(first, first + pageSize);
    const shownFrom = visible.length ? first + 1 : 0;
    const shownTo = Math.min(first + pageServers.length, visible.length);
    document.getElementById("server-count").textContent = `显示 ${shownFrom}–${shownTo} / ${visible.length} 台服务器`;
    document.getElementById("page-indicator").textContent = `${currentPage} / ${pageCount}`;
    document.getElementById("previous-page").disabled = currentPage <= 1;
    document.getElementById("next-page").disabled = currentPage >= pageCount;
    if (!visible.length) {
      rows.innerHTML = '<tr><td colspan="8" class="empty-state">没有符合条件的服务器</td></tr>';
      return;
    }
    rows.innerHTML = pageServers.map((server) => {
      const metrics = server.metrics;
      return `<tr data-server-id="${escapeHtml(server.id)}" tabindex="0" aria-label="查看 ${escapeHtml(server.name)} 详情">
        <td><div class="server-cell"><span class="server-glyph">▤</span><span class="server-info"><strong>${escapeHtml(server.name)}</strong><small>${escapeHtml(server.host)}</small></span></div></td>
        <td><span class="status ${statusClass(server.status)}"><i></i>${statusText(server.status)}</span></td>
        <td><div class="config-summary"><strong>${server.cpu_cores} vCPU</strong><small>${escapeHtml(server.cpu_model)}</small><small>${metrics.memory_total_gb.toFixed(1)} GB · ${metrics.disk_total_gb.toFixed(1)} GB</small></div></td>
        <td>${metricCell(metrics.cpu_percent, 100, "%", "CPU")}</td>
        <td>${metricCell(metrics.memory_used_gb, metrics.memory_total_gb, "GB", "内存")}</td>
        <td>${metricCell(metrics.disk_used_gb, metrics.disk_total_gb, "GB", "磁盘")}</td>
        <td class="region-cell">${escapeHtml(server.region)}</td><td class="row-actions"><button type="button" data-action="agent" data-id="${escapeHtml(server.id)}">部署命令 / Token</button><button type="button" data-action="edit" data-id="${escapeHtml(server.id)}" aria-label="编辑 ${escapeHtml(server.name)}">编辑</button><button type="button" class="delete-row-button" data-action="delete" data-id="${escapeHtml(server.id)}" aria-label="删除 ${escapeHtml(server.name)}">删除</button><span>›</span></td>
      </tr>`;
    }).join("");
  }

  function refreshRegions() {
    const previous = regionFilter.value;
    const regions = [...new Set(servers.map((server) => server.region))].sort((a, b) => a.localeCompare(b));
    regionFilter.innerHTML = '<option value="all">全部地区</option>' + regions.map((region) => `<option value="${escapeHtml(region)}">${escapeHtml(region)}</option>`).join("");
    regionFilter.value = regions.includes(previous) ? previous : "all";
  }

  function renderSummary(summary) {
    document.getElementById("total-servers").textContent = summary.total_servers;
    document.getElementById("online-servers").textContent = summary.online_servers;
    document.getElementById("offline-servers").textContent = summary.offline_servers;
    document.getElementById("average-cpu").textContent = Number(summary.average_cpu_percent).toFixed(1);
    document.getElementById("average-cpu-bar").style.width = progressWidth(summary.average_cpu_percent);
  }

  async function showDetails(id) {
    try {
      const server = await window.VpsApi.server(id);
      const metrics = server.metrics;
      document.getElementById("server-detail-content").innerHTML = `<div class="detail-content">
        <div class="detail-title"><span class="server-glyph">▤</span><div><h2>${escapeHtml(server.name)}</h2><p>${escapeHtml(server.host)} · ${escapeHtml(server.region)}</p></div><span class="status ${statusClass(server.status)}"><i></i>${statusText(server.status)}</span></div>
        <div class="detail-grid">
          <div class="detail-item"><span>CPU 使用率</span><strong>${Number(metrics.cpu_percent).toFixed(1)}%</strong></div>
          <div class="detail-item"><span>运行时间</span><strong>${escapeHtml(server.uptime)}</strong></div>
          <div class="detail-item"><span>内存使用</span><strong>${metrics.memory_used_gb.toFixed(1)} / ${metrics.memory_total_gb.toFixed(1)} GB</strong></div>
          <div class="detail-item"><span>磁盘使用</span><strong>${metrics.disk_used_gb.toFixed(1)} / ${metrics.disk_total_gb.toFixed(1)} GB</strong></div>
          <div class="detail-item"><span>操作系统</span><strong>${escapeHtml(server.operating_system)}</strong></div>
          <div class="detail-item"><span>服务商</span><strong>${escapeHtml(server.provider)}</strong></div>
        </div></div>`;
      dialog.showModal();
    } catch (error) { showToast(error.message); }
  }

  let toastTimer;
  function showToast(message) {
    const toast = document.getElementById("toast");
    toast.textContent = message;
    toast.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove("show"), 2600);
  }

  function setFormError(message) {
    const error = document.getElementById("form-error");
    error.textContent = message;
    error.hidden = !message;
  }

  function validIpAddress(value) {
    const host = value.trim();
    if (/^\d{1,3}(\.\d{1,3}){3}$/.test(host)) {
      return host.split(".").every((part) => Number(part) <= 255 && String(Number(part)) === part);
    }
    if (!host.includes(":")) return false;
    try { new URL(`http://[${host}]/`); return true; } catch (_) { return false; }
  }

  function setFormValue(name, value) {
    serverForm.elements.namedItem(name).value = value;
  }

  function openServerForm(server) {
    serverForm.reset();
    setFormError("");
    serverForm.dataset.serverId = server ? server.id : "";
    document.getElementById("server-form-title").textContent = server ? "编辑服务器" : "添加服务器";
    document.getElementById("form-submit").textContent = server ? "保存修改" : "添加服务器";
    if (server) {
      setFormValue("name", server.name);
      setFormValue("host", server.host);
      setFormValue("region", server.region);
      setFormValue("provider", server.provider);
      setFormValue("operating_system", server.operating_system);
      setFormValue("cpu_model", server.cpu_model);
      setFormValue("cpu_cores", server.cpu_cores);
      setFormValue("memory_total_gb", server.metrics.memory_total_gb);
      setFormValue("disk_total_gb", server.metrics.disk_total_gb);
      setFormValue("notes", server.notes || "");
      setFormValue("tags", (server.tags || []).join(", "));
    }
    formDialog.showModal();
  }

  function formPayload() {
    const value = (name) => serverForm.elements.namedItem(name).value.trim();
    return {
      name: value("name"),
      host: value("host"),
      region: value("region"),
      provider: value("provider"),
      operating_system: value("operating_system"),
      cpu_model: value("cpu_model"),
      cpu_cores: Number(value("cpu_cores")) || 1,
      memory_total_gb: Number(value("memory_total_gb")) || 1,
      disk_total_gb: Number(value("disk_total_gb")) || 1,
      notes: value("notes"),
      tags: value("tags").split(",").map((tag) => tag.trim()).filter(Boolean)
    };
  }

  async function saveServer(event) {
    event.preventDefault();
    setFormError("");
    if (!serverForm.reportValidity()) return;
    const payload = formPayload();
    if (!validIpAddress(payload.host)) {
      setFormError("请输入有效的 IPv4 或 IPv6 地址。");
      return;
    }
    const editingId = serverForm.dataset.serverId;
    const duplicate = servers.find((server) => server.id !== editingId && (
      server.name.trim().toLowerCase() === payload.name.toLowerCase() ||
      server.host.trim().toLowerCase() === payload.host.toLowerCase()
    ));
    if (duplicate) {
      setFormError(`名称或 IP 已被“${duplicate.name}”使用。`);
      return;
    }
    const submit = document.getElementById("form-submit");
    submit.disabled = true;
    try {
      if (editingId) await window.VpsApi.updateServer(editingId, payload);
      else {
        const created = await window.VpsApi.createServer(payload);
        const token = await window.VpsApi.issueAgentToken(created.id);
        window.prompt("请复制一次性 Agent Token，并部署到 VPS。关闭后无法再次查看。", token.token);
      }
      formDialog.close();
      currentPage = 1;
      await loadData();
      showToast(editingId ? "服务器配置已更新。" : "服务器已添加。");
    } catch (error) {
      setFormError(error.message);
    } finally { submit.disabled = false; }
  }

  function openDeleteConfirmation(server) {
    deleteDialog.dataset.serverId = server.id;
    document.getElementById("delete-message").textContent = `确定删除“${server.name}”（${server.host}）吗？`;
    deleteDialog.showModal();
  }

  async function deleteSelectedServer() {
    const serverId = deleteDialog.dataset.serverId;
    const button = document.getElementById("delete-confirm");
    button.disabled = true;
    try {
      await window.VpsApi.deleteServer(serverId);
      deleteDialog.close();
      await loadData();
      showToast("服务器记录已删除。");
    } catch (error) {
      showToast(error.message);
    } finally { button.disabled = false; }
  }

  function handleRowAction(event) {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    event.stopPropagation();
    const server = servers.find((item) => item.id === button.dataset.id);
    if (!server) return;
    if (button.dataset.action === "agent") {
      issueAgentToken(server);
      return;
    }
    if (button.dataset.action === "edit") openServerForm(server);
    if (button.dataset.action === "delete") openDeleteConfirmation(server);
  }

  async function issueAgentToken(server) {
    try {
      const response = await window.VpsApi.issueAgentToken(server.id);
      const command = "export VPS_PANEL_URL=\"" + window.location.origin + "\"\n" +
        "export VPS_AGENT_SERVER_ID=\"" + server.id + "\"\n" +
        "export VPS_AGENT_TOKEN=\"" + response.token + "\"\n" +
        "python3 agent/vps_agent.py";
      document.getElementById("agent-command").textContent = command;
      agentDialog.showModal();
    } catch (error) { showToast(error.message); }
  }

  async function loadData() {
    refreshButton.disabled = true;
    try {
      const [summary, serverList] = await Promise.all([window.VpsApi.summary(), window.VpsApi.servers()]);
      renderSummary(summary);
      servers = serverList;
      refreshRegions();
      renderRows();
      document.getElementById("last-updated").textContent = `更新于 ${new Date().toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })}`;
    } catch (error) {
      rows.innerHTML = `<tr><td colspan="8" class="empty-state">无法加载数据：${escapeHtml(error.message)}</td></tr>`;
      showToast("连接后端失败，请确认服务已启动。");
    } finally { refreshButton.disabled = false; }
  }

  rows.addEventListener("click", (event) => {
    if (event.target.closest("button[data-action]")) {
      handleRowAction(event);
      return;
    }
    const row = event.target.closest("tr[data-server-id]");
    if (row) window.location.assign(`/servers/${encodeURIComponent(row.dataset.serverId)}`);
  });
  rows.addEventListener("keydown", (event) => {
    if ((event.key === "Enter" || event.key === " ") && event.target.matches("tr[data-server-id]")) {
      event.preventDefault();
      window.location.assign(`/servers/${encodeURIComponent(event.target.dataset.serverId)}`);
    }
  });
  search.addEventListener("input", () => { currentPage = 1; renderRows(); });
  refreshButton.addEventListener("click", loadData);
  statusFilter.addEventListener("change", () => { currentPage = 1; renderRows(); });
  regionFilter.addEventListener("change", () => { currentPage = 1; renderRows(); });
  pageSizeSelect.addEventListener("change", () => { currentPage = 1; renderRows(); });
  document.getElementById("previous-page").addEventListener("click", () => { currentPage -= 1; renderRows(); });
  document.getElementById("next-page").addEventListener("click", () => { currentPage += 1; renderRows(); });
  document.getElementById("add-server").addEventListener("click", () => openServerForm(null));
  serverForm.addEventListener("submit", saveServer);
  document.getElementById("form-close").addEventListener("click", () => formDialog.close());
  document.getElementById("form-cancel").addEventListener("click", () => formDialog.close());
  document.getElementById("delete-close").addEventListener("click", () => deleteDialog.close());
  document.getElementById("delete-cancel").addEventListener("click", () => deleteDialog.close());
  document.getElementById("delete-confirm").addEventListener("click", deleteSelectedServer);
  loadData();
})();
