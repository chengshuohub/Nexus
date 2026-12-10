"use strict";

(() => {
  const serverId = decodeURIComponent(window.location.pathname.split("/").filter(Boolean).pop() || "");
  const rangeButtons = Array.from(document.querySelectorAll(".range-button"));
  let currentRange = "1h";
  let currentServer = null;

  const percentValue = (value) => {
    const number = Number(value);
    return Number.isFinite(number) ? Math.max(0, Math.min(100, number)) : 0;
  };
  const percentText = (value) => `${percentValue(value).toFixed(1)}%`;
  const safeNumber = (value) => {
    const number = Number(value);
    return Number.isFinite(number) ? number : 0;
  };
  const formatRate = (value) => {
    const number = Math.max(0, safeNumber(value));
    const units = ["B/s", "KB/s", "MB/s", "GB/s"];
    let index = 0;
    let scaled = number * 1048576;
    while (scaled >= 1024 && index < units.length - 1) { scaled /= 1024; index += 1; }
    return { value: scaled.toFixed(index ? 2 : 0), unit: units[index] };
  };
  const formatDate = (value) => {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString("zh-CN", { dateStyle: "medium", timeStyle: "short" });
  };
  const formatTime = (value, range) => {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "";
    return range === "7d"
      ? date.toLocaleDateString("zh-CN", { month: "2-digit", day: "2-digit" })
      : date.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" });
  };
  const escapeHtml = (value) => String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[char]));
  const setText = (id, value) => { document.getElementById(id).textContent = value; };
  const showError = (message) => {
    const box = document.getElementById("detail-error");
    box.textContent = message;
    box.hidden = false;
  };

  function setResource(prefix, used, total) {
    const safeUsed = Math.max(0, safeNumber(used));
    const safeTotal = Math.max(0, safeNumber(total));
    const ratio = safeTotal > 0 ? (safeUsed / safeTotal) * 100 : 0;
    const shown = percentValue(ratio);
    setText(`${prefix}-value`, percentText(ratio));
    document.getElementById(`${prefix}-bar`).style.width = `${shown}%`;
    return shown;
  }

  function renderServer(server) {
    const metrics = server.metrics || {};
    document.title = `${server.name} · VPS 管理面板`;
    setText("server-name", server.name || "未命名服务器");
    setText("server-subtitle", `${server.host || "—"} · ${server.region || "—"}`);
    const status = document.getElementById("server-status");
    const statusMap = { online: ["在线", "online"], offline: ["离线", "offline"], unknown: ["未知", "unknown"] };
    const displayStatus = statusMap[server.status] || statusMap.unknown;
    status.className = `status ${displayStatus[1]}`;
    status.innerHTML = `<i></i>${displayStatus[0]}`;
    setResource("cpu", metrics.cpu_percent, 100);
    setResource("memory", metrics.memory_used_gb, metrics.memory_total_gb);
    setResource("disk", metrics.disk_used_gb, metrics.disk_total_gb);
    setText("cpu-model-caption", server.cpu_model || "等待 Agent 上报");
    setText("cpu-core-caption", server.cpu_cores > 0 ? `${safeNumber(server.cpu_cores)} 核` : "—");
    setText("memory-capacity", `${safeNumber(metrics.memory_used_gb).toFixed(1)} / ${safeNumber(metrics.memory_total_gb).toFixed(1)} GB`);
    setText("disk-capacity", `${safeNumber(metrics.disk_used_gb).toFixed(1)} / ${safeNumber(metrics.disk_total_gb).toFixed(1)} GB`);
    const upload = formatRate(metrics.network_upload_mb_s);
    const download = formatRate(metrics.network_download_mb_s);
    setText("upload-speed", upload.value);
    setText("download-speed", download.value);
    setText("upload-unit", upload.unit);
    setText("download-unit", download.unit);
    setText("collected-at", formatDate(metrics.collected_at));
    setText("server-host", server.host || "—");
    setText("server-region", server.region || "—");
    setText("server-os", server.operating_system || "—");
    setText("server-cpu-model", server.cpu_model || "—");
    setText("server-cpu-cores", server.cpu_cores > 0 ? `${safeNumber(server.cpu_cores)} 核` : "等待 Agent 上报");
    setText("server-memory-total", `${safeNumber(metrics.memory_total_gb).toFixed(1)} GB`);
    setText("server-disk-total", `${safeNumber(metrics.disk_total_gb).toFixed(1)} GB`);
    setText("server-created", formatDate(server.created_at));
    setText("server-updated", formatDate(server.updated_at));
    setText("server-provider", server.provider || "—");
    setText("server-tags", Array.isArray(server.tags) && server.tags.length ? server.tags.join(", ") : "—");
    setText("server-notes", server.notes || "—");
    currentServer = server;
  }

  function fillServerSwitch(servers) {
    const select = document.getElementById("server-switch");
    select.innerHTML = servers.map((server) => `<option value="${escapeHtml(server.id)}">${server.status === "online" ? "●" : "○"} ${escapeHtml(server.name)}</option>`).join("");
    select.value = serverId;
  }

  function drawChart(elementId, points, series, range, fixedMaximum) {
    const element = document.getElementById(elementId);
    const width = 760;
    const height = 230;
    const padding = { top: 12, right: 14, bottom: 34, left: 40 };
    const plotWidth = width - padding.left - padding.right;
    const plotHeight = height - padding.top - padding.bottom;
    const values = points.flatMap((point) => series.map((item) => safeNumber(point[item.key])));
    const maximum = fixedMaximum || Math.max(1, ...values) * 1.15;
    const x = (index) => padding.left + (points.length <= 1 ? 0 : index / (points.length - 1)) * plotWidth;
    const y = (value) => padding.top + plotHeight - (Math.max(0, Math.min(maximum, value)) / maximum) * plotHeight;
    const grid = [0, 1, 2, 3, 4].map((step) => {
      const gridY = padding.top + (plotHeight * step) / 4;
      const label = (maximum * (4 - step) / 4).toFixed(fixedMaximum ? 0 : 1);
      return `<line x1="${padding.left}" y1="${gridY}" x2="${width - padding.right}" y2="${gridY}" class="chart-gridline"/><text x="${padding.left - 8}" y="${gridY + 3}" text-anchor="end" class="chart-axis-label">${label}</text>`;
    }).join("");
    const paths = series.map((item) => {
      const coordinates = points.map((point, index) => `${x(index).toFixed(2)},${y(safeNumber(point[item.key])).toFixed(2)}`).join(" ");
      return `<polyline points="${coordinates}" class="chart-line ${item.className}"/>`;
    }).join("");
    const labelIndexes = [0, Math.floor((points.length - 1) / 3), Math.floor(2 * (points.length - 1) / 3), points.length - 1];
    const labels = [...new Set(labelIndexes)].map((index) => `<text x="${x(index)}" y="${height - 8}" text-anchor="${index === 0 ? "start" : index === points.length - 1 ? "end" : "middle"}" class="chart-axis-label">${formatTime(points[index].timestamp, range)}</text>`).join("");
    element.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" preserveAspectRatio="none">${grid}${paths}${labels}</svg>`;
  }

  function renderHistory(history) {
    const points = history.points || [];
    if (!points.length) {
      ["cpu-chart", "memory-chart", "disk-chart", "network-chart"].forEach((id) => {
        document.getElementById(id).innerHTML = '<div class="empty-state">该时间范围暂无 Agent 采样记录</div>';
      });
      return;
    }
    drawChart("cpu-chart", points, [{ key: "cpu_percent", className: "line-violet" }], currentRange, 100);
    drawChart("memory-chart", points, [{ key: "memory_percent", className: "line-blue" }], currentRange, 100);
    drawChart("disk-chart", points, [{ key: "disk_percent", className: "line-amber" }], currentRange, 100);
    drawChart("network-chart", points, [
      { key: "network_upload_mb_s", className: "line-green" },
      { key: "network_download_mb_s", className: "line-blue" }
    ], currentRange, null);
  }

  async function loadHistory() {
    rangeButtons.forEach((button) => { button.disabled = true; });
    try {
      const history = await window.VpsApi.history(serverId, currentRange);
      renderHistory(history);
      const sourceNote = history.source === "simulated" ? "（演示模拟数据）" : "";
      document.getElementById("detail-updated").textContent = `更新于 ${new Date().toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })}${sourceNote}`;
    } catch (error) {
      showError(`无法加载监控趋势：${error.message}`);
    } finally { rangeButtons.forEach((button) => { button.disabled = false; }); }
  }

  async function loadPage() {
    const refreshButton = document.getElementById("detail-refresh");
    const errorBox = document.getElementById("detail-error");
    refreshButton.disabled = true;
    errorBox.hidden = true;
    try {
      const [server, servers] = await Promise.all([window.VpsApi.server(serverId), window.VpsApi.servers()]);
      renderServer(server);
      fillServerSwitch(servers);
      await loadHistory();
    } catch (error) {
      showError(error.message.includes("404") ? "没有找到这台服务器。请返回总览并选择有效的服务器。" : `无法加载服务器信息：${error.message}`);
      document.getElementById("server-name").textContent = "服务器不可用";
    } finally { refreshButton.disabled = false; }
  }

  document.getElementById("detail-refresh").addEventListener("click", loadPage);
  document.getElementById("server-switch").addEventListener("change", (event) => {
    window.location.assign(`/servers/${encodeURIComponent(event.target.value)}`);
  });
  rangeButtons.forEach((button) => button.addEventListener("click", async () => {
    currentRange = button.dataset.range;
    rangeButtons.forEach((item) => item.classList.toggle("active", item === button));
    if (currentServer) await loadHistory();
  }));
  document.querySelector(".back-link").addEventListener("click", (event) => {
    if (window.history.length > 1 && document.referrer.startsWith(window.location.origin)) {
      event.preventDefault();
      window.history.back();
    }
  });
  loadPage();
  setInterval(() => {
    if (!document.hidden && currentServer) loadPage();
  }, 30000);
})();
