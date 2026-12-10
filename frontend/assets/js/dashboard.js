"use strict";

// Nexus VPS panel — Vue 3 single-page app (no build step).
const { createApp, ref, reactive, computed, onMounted, onUnmounted } = Vue;

const I18N = {
  zh: {
    overview:"总览", servers:"服务器", usersAudit:"用户与审计", refresh:"刷新", userMgmt:"用户管理",
    logout:"退出", dashboard:"服务器总览", dashboardSub:"监控你的基础设施运行状态与资源使用情况。",
    total:"服务器总数", onlineServers:"在线服务器", offlineServers:"离线服务器", expiring:"14 天内到期",
    avgCpu:"平均 CPU 使用率", trend:"全部服务器趋势（24h）", trendLegend:"紫=平均 CPU% · 蓝=下载 MB/s · 绿=上传 MB/s",
    searchPh:"搜索名称或 IP…", allStatus:"全部状态", allProviders:"全部服务商", allTags:"全部标签",
    bulkAdd:"批量添加", addServer:"＋ 添加服务器", empty:"没有符合条件的服务器", edit:"编辑", del:"删除",
    memory:"内存", disk:"磁盘", config:"配置", region:"区域", status:"状态", server:"服务器",
    online:"在线", offline:"离线", unknown:"未知", viewer:"查看者", operator:"操作员", admin:"管理员",
    prev:"上一页", next:"下一页", pageInfo:"共 {n} 台 · 第 {p} / {c} 页",
    footer:"实时同步自 Agent · 每 30 秒自动刷新", updated:"更新于",
    back:"← 返回总览", cpuUsage:"CPU 使用率", network:"网络速率", load1:"系统负载（1 分钟）",
    memoryUsed:"内存用量", monthlyTraffic:"每月流量", instanceInfo:"实例信息", resetToken:"重置 Token",
    avg:"平均", peak:"峰值", expired:"已到期", expiresIn:"{d} 天后到期", expiresOn:"{d} 到期",
    local:"🏠 本地", localSub:"本机 / 内网", dataAsOf:"数据截至", waitingAgent:"等待 Agent 上报",
    cores:"核", loadHint:"负载低于核数即健康", totalGb:"总量",
    usersTitle:"用户管理", usersSub:"新注册用户默认查看权限，管理员可在此分配角色。",
    createViewerTitle:"为他人创建查看账号", username:"用户名", initPassword:"初始密码",
    createViewer:"创建查看账号", user:"用户", role:"角色", registeredAt:"注册时间",
    assignRole:"分配权限", actions:"操作", auditLog:"操作审计日志", noRecords:"暂无记录",
    time:"时间", actor:"操作者", action:"操作", target:"对象", resetPassword:"重置密码", you:"（你）",
    login:"登录面板", createAdmin:"创建管理员账号", password:"密码",
    theme_glass:"深色玻璃", theme_minimal:"浅色极简", theme_terminal:"终端黑客", theme_bento:"Bento 卡片",
    theme_enterprise:"企业后台", theme_neumorph:"拟态柔和", theme_gradient:"渐变活力", theme_swiss:"瑞士蓝图",
    switchTheme:"切换主题", switchLang:"切换语言", viewerOnly:"该账号只能查看，不能修改或删除任何服务器。", roleViewer:"查看者（只读）", roleOperator:"操作员（可管理服务器）", roleAdmin:"管理员（全部权限）", exportBackup:"导出备份", usernamePh:"3-64 位字母、数字、_ . -", initPasswordPh:"至少 8 位，创建后告诉对方"
  },
  en: {
    overview:"Overview", servers:"Servers", usersAudit:"Users & Audit", refresh:"Refresh", userMgmt:"Users",
    logout:"Log out", dashboard:"Server Overview", dashboardSub:"Monitor your infrastructure status and resource usage.",
    total:"Total Servers", onlineServers:"Online", offlineServers:"Offline", expiring:"Expiring in 14 days",
    avgCpu:"Average CPU", trend:"All Servers Trend (24h)", trendLegend:"Purple=avg CPU% · Blue=download MB/s · Green=upload MB/s",
    searchPh:"Search name or IP…", allStatus:"All statuses", allProviders:"All providers", allTags:"All tags",
    bulkAdd:"Bulk Add", addServer:"＋ Add Server", empty:"No matching servers", edit:"Edit", del:"Delete",
    memory:"Memory", disk:"Disk", config:"Config", region:"Region", status:"Status", server:"Server",
    online:"Online", offline:"Offline", unknown:"Unknown", viewer:"Viewer", operator:"Operator", admin:"Admin",
    prev:"Prev", next:"Next", pageInfo:"{n} servers · Page {p} / {c}",
    footer:"Synced from Agent · auto-refresh every 30s", updated:"Updated",
    back:"← Back", cpuUsage:"CPU Usage", network:"Network", load1:"Load (1 min)",
    memoryUsed:"Memory Used", monthlyTraffic:"Monthly Traffic", instanceInfo:"Instance Info", resetToken:"Reset Token",
    avg:"Avg", peak:"Peak", expired:"Expired", expiresIn:"Expires in {d}d", expiresOn:"Expires {d}",
    local:"🏠 Local", localSub:"Local / LAN", dataAsOf:"Data as of", waitingAgent:"Waiting for Agent",
    cores:"cores", loadHint:"Healthy when load is below core count", totalGb:"Total",
    usersTitle:"User Management", usersSub:"New users are viewers by default; admins assign roles here.",
    createViewerTitle:"Create a viewer account", username:"Username", initPassword:"Initial password",
    createViewer:"Create viewer", user:"User", role:"Role", registeredAt:"Registered",
    assignRole:"Assign role", actions:"Actions", auditLog:"Audit Log", noRecords:"No records",
    time:"Time", actor:"Actor", action:"Action", target:"Target", resetPassword:"Reset password", you:"(you)",
    login:"Log In", createAdmin:"Create Admin Account", password:"Password",
    theme_glass:"Dark Glass", theme_minimal:"Light Minimal", theme_terminal:"Terminal", theme_bento:"Bento Cards",
    theme_enterprise:"Enterprise", theme_neumorph:"Neumorphism", theme_gradient:"Gradient", theme_swiss:"Swiss Blueprint",
    switchTheme:"Switch theme", switchLang:"Switch language", viewerOnly:"This account can only view; it cannot modify or delete servers.", roleViewer:"Viewer (read-only)", roleOperator:"Operator (manage servers)", roleAdmin:"Admin (full access)", exportBackup:"Export backup", usernamePh:"3-64 letters, digits, _ . -", initPasswordPh:"At least 8 characters; share it with them"
  }
};

const app = createApp({
  setup() {
    const loading = ref(true);
    const authRequired = ref(false);
    const needsSetup = ref(false);
    const needsDeploy = ref(false);
    const deployForm = reactive({ provider: "sqlite", host: "127.0.0.1", port: 3306, database: "vps_panel", username: "", password: "" });
    const deployError = ref("");
    const deployBusy = ref(false);
    const user = ref(null);
    const authMode = ref("login"); // login | register
    const authForm = reactive({ username: "", password: "" });
    const authError = ref("");
    const authBusy = ref(false);
    const THEMES = [
      { id: "glass", label: "深色玻璃" }, { id: "minimal", label: "浅色极简" },
      { id: "terminal", label: "终端黑客" }, { id: "bento", label: "Bento 卡片" },
      { id: "enterprise", label: "企业后台" }, { id: "neumorph", label: "拟态柔和" },
      { id: "gradient", label: "渐变活力" }, { id: "swiss", label: "瑞士蓝图" }
    ];
    const savedTheme = localStorage.getItem("vps-panel-theme");
    const theme = ref(THEMES.some((x) => x.id === savedTheme) ? savedTheme : "glass");
    const lang = ref(localStorage.getItem("vps-panel-lang") === "en" ? "en" : "zh");
    function t(key, vars) {
      let s = (I18N[lang.value] && I18N[lang.value][key]) || I18N.zh[key] || key;
      if (vars) for (const k in vars) s = s.replace("{" + k + "}", vars[k]);
      return s;
    }
    function setLang(v) {
      lang.value = v === "en" ? "en" : "zh";
      localStorage.setItem("vps-panel-lang", lang.value);
      document.documentElement.lang = lang.value === "en" ? "en" : "zh-CN";
    }
    const STATUS_LABEL = computed(() => ({
      online: t("online"), offline: t("offline"), unknown: t("unknown")
    }));
    const ROLE_LABEL = computed(() => ({
      viewer: t("viewer"), operator: t("operator"), admin: t("admin")
    }));

    const view = ref("dashboard"); // dashboard | detail | users
    const summary = ref({ total_servers: 0, online_servers: 0, offline_servers: 0, average_cpu_percent: 0 });
    const servers = ref([]);
    const search = ref("");
    const statusFilter = ref("all");
    const providerFilter = ref("all");
    const tagFilter = ref("all");
    const auditEntries = ref([]);
    const dashTrend = ref([]);
    const updatedAt = ref("");
    const toast = ref("");
    let toastTimer = null;

    const detail = ref(null);
    const monthly = ref([]);
    const trend = ref({ points: [], source: "empty" });
    const range = ref("1h");

    const users = ref([]);
    const newUser = reactive({ username: "", password: "" });
    const newUserError = ref("");

    const formDialog = ref(null);
    const tokenDialog = ref(null);
    const editing = ref(null);
    const form = reactive({ name: "", host: "", region: "", provider: "", notes: "", tags: "", expires_at: "", price: "" });
    const formError = ref("");
    const deployCommand = ref("");

    const allProviders = computed(() =>
      [...new Set(servers.value.map((s) => s.provider).filter(Boolean))].sort());
    const allTags = computed(() =>
      [...new Set(servers.value.flatMap((s) => s.tags || []))].sort());
    const expiringSoon = computed(() => servers.value.filter((s) => {
      if (!s.expires_at) return false;
      const days = (new Date(s.expires_at) - Date.now()) / 86400000;
      return days <= 14;
    }).length);
    const FLAGS = {
      "United States": "🇺🇸", "Singapore": "🇸🇬", "China": "🇨🇳", "Japan": "🇯🇵",
      "Hong Kong": "🇭🇰", "Taiwan": "🇹🇼", "South Korea": "🇰🇷", "Korea": "🇰🇷",
      "Germany": "🇩🇪", "United Kingdom": "🇬🇧", "France": "🇫🇷", "Netherlands": "🇳🇱",
      "Canada": "🇨🇦", "Australia": "🇦🇺", "India": "🇮🇳", "Russia": "🇷🇺",
      "Brazil": "🇧🇷", "Spain": "🇪🇸", "Italy": "🇮🇹", "Switzerland": "🇨🇭",
      "Sweden": "🇸🇪", "Norway": "🇳🇴", "Finland": "🇫🇮", "Poland": "🇵🇱",
      "Turkey": "🇹🇷", "Türkiye": "🇹🇷", "Vietnam": "🇻🇳", "Thailand": "🇹🇭",
      "Malaysia": "🇲🇾", "Indonesia": "🇮🇩", "Philippines": "🇵🇭", "Mexico": "🇲🇽",
      "Argentina": "🇦🇷", "Chile": "🇨🇱", "South Africa": "🇿🇦", "Egypt": "🇪🇬",
      "United Arab Emirates": "🇦🇪", "Israel": "🇮🇱", "Ireland": "🇮🇪",
      "Austria": "🇦🇹", "Belgium": "🇧🇪", "Czechia": "🇨🇿", "Denmark": "🇩🇰",
      "Portugal": "🇵🇹", "Greece": "🇬🇷", "Romania": "🇷🇴", "Ukraine": "🇺🇦",
      "New Zealand": "🇳🇿", "Iceland": "🇮🇸", "Luxembourg": "🇱🇺", "Estonia": "🇪🇪",
      "Latvia": "🇱🇻", "Lithuania": "🇱🇹", "Bulgaria": "🇧🇬", "Croatia": "🇭🇷",
      "Serbia": "🇷🇸", "Hungary": "🇭🇺", "Slovakia": "🇸🇰", "Slovenia": "🇸🇮"
    };
    const COUNTRY_ZH = {
      "United States": "美国", "Singapore": "新加坡", "China": "中国", "Japan": "日本",
      "Hong Kong": "中国香港", "Taiwan": "中国台湾", "South Korea": "韩国", "Korea": "韩国",
      "Germany": "德国", "United Kingdom": "英国", "France": "法国", "Netherlands": "荷兰",
      "Canada": "加拿大", "Australia": "澳大利亚", "India": "印度", "Russia": "俄罗斯",
      "Brazil": "巴西", "Spain": "西班牙", "Italy": "意大利", "Switzerland": "瑞士",
      "Sweden": "瑞典", "Norway": "挪威", "Finland": "芬兰", "Poland": "波兰",
      "Turkey": "土耳其", "Türkiye": "土耳其", "Vietnam": "越南", "Thailand": "泰国",
      "Malaysia": "马来西亚", "Indonesia": "印度尼西亚", "Philippines": "菲律宾",
      "Mexico": "墨西哥", "Argentina": "阿根廷", "Chile": "智利", "South Africa": "南非",
      "Egypt": "埃及", "United Arab Emirates": "阿联酋", "Israel": "以色列",
      "Ireland": "爱尔兰", "Austria": "奥地利", "Belgium": "比利时", "Czechia": "捷克",
      "Denmark": "丹麦", "Portugal": "葡萄牙", "Greece": "希腊", "Romania": "罗马尼亚",
      "Ukraine": "乌克兰", "New Zealand": "新西兰", "Iceland": "冰岛",
      "Luxembourg": "卢森堡", "Estonia": "爱沙尼亚", "Latvia": "拉脱维亚",
      "Lithuania": "立陶宛", "Bulgaria": "保加利亚", "Croatia": "克罗地亚",
      "Serbia": "塞尔维亚", "Hungary": "匈牙利", "Slovakia": "斯洛伐克", "Slovenia": "斯洛文尼亚"
    };
    function regionLabel(region) {
      if (!region || region === "未知" || region === "本地") return t("local");
      const parts = region.split("·").map((x) => x.trim());
      if (lang.value === "en") {
        const city = parts[1] && parts[1] !== parts[0] ? " · " + parts[1] : "";
        return flagFor(region) + " " + parts[0] + city;
      }
      const countryZh = COUNTRY_ZH[parts[0]];
      const cityZh = parts[1] ? CITY_ZH[parts[1]] : "";
      if (countryZh) {
        return flagFor(region) + " " + countryZh + (cityZh && cityZh !== countryZh ? " · " + cityZh : "");
      }
      return flagFor(region) + " " + region;
    }
    function regionSub(region) {
      return (!region || region === "未知") ? t("localSub") : region;
    }
    const CITY_ZH = {
      "Los Angeles": "洛杉矶", "San Jose": "圣何塞", "San Francisco": "旧金山",
      "Seattle": "西雅图", "New York": "纽约", "Chicago": "芝加哥", "Dallas": "达拉斯",
      "Houston": "休斯敦", "Phoenix": "凤凰城", "Denver": "丹佛", "Atlanta": "亚特兰大",
      "Miami": "迈阿密", "Ashburn": "阿什本", "Virginia": "弗吉尼亚", "Oregon": "俄勒冈",
      "Singapore": "新加坡", "Tokyo": "东京", "Osaka": "大阪", "Seoul": "首尔",
      "Hong Kong": "香港", "Taipei": "台北", "Shanghai": "上海", "Beijing": "北京",
      "Shenzhen": "深圳", "Guangzhou": "广州", "Jinan": "济南", "Hangzhou": "杭州",
      "Chengdu": "成都", "Wuhan": "武汉", "Nanjing": "南京", "Tianjin": "天津",
      "Chongqing": "重庆", "Xian": "西安", "Suzhou": "苏州", "Dongguan": "东莞",
      "Frankfurt": "法兰克福", "London": "伦敦", "Paris": "巴黎", "Amsterdam": "阿姆斯特丹",
      "Toronto": "多伦多", "Vancouver": "温哥华", "Sydney": "悉尼", "Melbourne": "墨尔本",
      "Mumbai": "孟买", "Delhi": "德里", "Bangalore": "班加罗尔", "Moscow": "莫斯科",
      "Sao Paulo": "圣保罗", "São Paulo": "圣保罗", "Madrid": "马德里", "Milan": "米兰",
      "Zurich": "苏黎世", "Stockholm": "斯德哥尔摩", "Warsaw": "华沙", "Istanbul": "伊斯坦布尔",
      "Hanoi": "河内", "Ho Chi Minh City": "胡志明市", "Bangkok": "曼谷",
      "Kuala Lumpur": "吉隆坡", "Jakarta": "雅加达", "Manila": "马尼拉",
      "Mexico City": "墨西哥城", "Buenos Aires": "布宜诺斯艾利斯", "Santiago": "圣地亚哥",
      "Johannesburg": "约翰内斯堡", "Cairo": "开罗", "Dubai": "迪拜", "Tel Aviv": "特拉维夫",
      "Dublin": "都柏林", "Vienna": "维也纳", "Brussels": "布鲁塞尔", "Prague": "布拉格",
      "Copenhagen": "哥本哈根", "Lisbon": "里斯本", "Athens": "雅典", "Bucharest": "布加勒斯特",
      "Kyiv": "基辅", "Kiev": "基辅", "Auckland": "奥克兰", "Reykjavik": "雷克雅未克",
      "Helsinki": "赫尔辛基", "Oslo": "奥斯陆", "Budapest": "布达佩斯", "Sofia": "索非亚",
      "Zagreb": "萨格勒布", "Belgrade": "贝尔格莱德", "Tallinn": "塔林", "Riga": "里加",
      "Vilnius": "维尔纽斯", "Luxembourg": "卢森堡", "Bratislava": "布拉迪斯拉发",
      "Ljubljana": "卢布尔雅那", "Fremont": "弗里蒙特", "Buffalo": "布法罗",
      "Las Vegas": "拉斯维加斯", "Salt Lake City": "盐湖城", "Kansas City": "堪萨斯城",
      "Minneapolis": "明尼阿波利斯", "Detroit": "底特律", "Boston": "波士顿",
      "Philadelphia": "费城", "Washington": "华盛顿", "Charlotte": "夏洛特",
      "Nuremberg": "纽伦堡", "Falkenstein": "法尔肯施泰因", "Helsinki ": "赫尔辛基"
    };
    function datacenterLabel(region) {
      if (!region || region === "未知") return lang.value === "en" ? "Local" : "本机";
      const parts = region.split("·").map((x) => x.trim());
      if (parts.length <= 1) return "—";
      const city = parts.slice(1).join(" · ");
      const zh = CITY_ZH[city];
      return zh && lang.value !== "en" ? city + "（" + zh + "）" : city;
    }
    function flagFor(region) {
      if (!region) return "🌐";
      const country = region.split("·")[0].trim();
      return FLAGS[country] || "🌐";
    }
    function donut(value, color) { const v = Math.max(0, Math.min(100, value || 0)); return `conic-gradient(${color} ${v * 3.6}deg, rgba(255,255,255,.12) 0deg)`; }
    function expiryLabel(s) {
      if (!s.expires_at) return "";
      const days = Math.ceil((new Date(s.expires_at) - Date.now()) / 86400000);
      return days < 0 ? t("expired") : days <= 14 ? t("expiresIn", { d: days }) : t("expiresOn", { d: s.expires_at });
    }
    function dashPoints(key, maxValue) {
      const points = dashTrend.value || [];
      if (!points.length) return "";
      const values = points.map((x) => Number(x[key]) || 0);
      const max = maxValue || Math.max(1, ...values) * 1.15;
      return values.map((v, i) => {
        const x = points.length <= 1 ? 0 : (i / (points.length - 1)) * 600;
        const y = 104 - (Math.max(0, Math.min(max, v)) / max) * 96;
        return x.toFixed(1) + "," + y.toFixed(1);
      }).join(" ");
    }
    const pageCount = computed(() => Math.max(1, Math.ceil(filtered.value.length / PAGE_SIZE)));
    const paged = computed(() => {
      const p = Math.min(page.value, pageCount.value);
      return filtered.value.slice((p - 1) * PAGE_SIZE, p * PAGE_SIZE);
    });
    const canWrite = computed(() => !authRequired.value || (user.value && user.value.role !== "viewer"));
    const isAdmin = computed(() => user.value && user.value.role === "admin");
    const page = ref(1);
    const PAGE_SIZE = 20;
    const filtered = computed(() => servers.value.filter((s) => {
      const q = search.value.trim().toLowerCase();
      const matchQ = !q || (s.name + " " + s.host).toLowerCase().includes(q);
      const matchS = statusFilter.value === "all" || s.status === statusFilter.value;
      const matchP = providerFilter.value === "all" || (s.provider || "") === providerFilter.value;
      const matchT = tagFilter.value === "all" || (s.tags || []).includes(tagFilter.value);
      return matchQ && matchS && matchP && matchT;
    }));

    function showToast(message) {
      if (message && !/[\u4e00-\u9fff]/.test(message)) {
        message = "操作没有成功，请稍后再试";
      }
      toast.value = message;
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => { toast.value = ""; }, 2800);
    }
    function applyTheme() {
      document.documentElement.dataset.theme = theme.value;
      localStorage.setItem("vps-panel-theme", theme.value);
    }
    function setTheme(id) { theme.value = id; applyTheme(); }
    const pct = (used, total) => (total > 0 ? Math.min(100, (used / total) * 100) : 0);
    const meterClass = (value) => (value >= 90 ? "danger" : value >= 75 ? "warn" : "");
    const fmtDate = (value) => {
      const d = new Date(value);
      return Number.isNaN(d.getTime()) ? "—" : d.toLocaleString(lang.value === "en" ? "en-US" : "zh-CN", { dateStyle: "medium", timeStyle: "short" });
    };
    function chartPoints(key, maxValue) {
      const points = trend.value.points || [];
      if (!points.length) return "";
      const values = points.map((p) => Number(p[key]) || 0);
      const max = maxValue || Math.max(1, ...values) * 1.15;
      return values.map((v, i) => {
        const x = points.length <= 1 ? 0 : (i / (points.length - 1)) * 300;
        const y = 104 - (Math.max(0, Math.min(max, v)) / max) * 96;
        return x.toFixed(1) + "," + y.toFixed(1);
      }).join(" ");
    }

    function chartArea(key, maxValue) {
      const points = trend.value.points || [];
      if (points.length < 2) return "";
      const pts = chartPoints(key, maxValue);
      return pts ? "0,110 " + pts + " 300,110" : "";
    }
    function chartStats(key, unit) {
      const values = (trend.value.points || []).map((p) => Number(p[key]) || 0);
      if (!values.length) return "";
      const avg = values.reduce((a, b) => a + b, 0) / values.length;
      return t("avg") + " " + avg.toFixed(1) + unit + " · " + t("peak") + " " + Math.max(...values).toFixed(1) + unit;
    }
    const chartHover = ref(null); // {id, index, xPct, time, lines:[{label,value}]}
    function chartHoverMove(event, id, series) {
      const points = trend.value.points || [];
      if (!points.length) { chartHover.value = null; return; }
      const rect = event.currentTarget.getBoundingClientRect();
      const ratio = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
      const index = Math.round(ratio * (points.length - 1));
      const point = points[index];
      chartHover.value = {
        id, index,
        xPct: points.length <= 1 ? 0 : (index / (points.length - 1)) * 100,
        time: point.timestamp ? fmtDate(point.timestamp) : "",
        lines: series.map(([key, label, unit]) => ({
          label, value: (Number(point[key]) || 0).toFixed(2) + (unit || "")
        }))
      };
    }
    function chartHoverLeave() { chartHover.value = null; }
    const info = (key, fallback) => {
      const v = detail.value && detail.value.agent_info
        ? detail.value.agent_info[key] : undefined;
      return v === undefined || v === null || v === "" ? (fallback || "—") : v;
    };
    function trafficBars() {
      const rows = monthly.value || [];
      const max = Math.max(0.001, ...rows.flatMap((r) => [r.download_gb, r.upload_gb]));
      const slot = rows.length ? 600 / rows.length : 600;
      return rows.map((r, i) => ({
        month: r.month.slice(2),
        x: i * slot + slot * 0.18,
        w: Math.max(4, slot * 0.26),
        downH: (r.download_gb / max) * 120,
        upH: (r.upload_gb / max) * 120,
        down: r.download_gb, up: r.upload_gb
      }));
    }
    async function loadDashboard() {
      const [sum, list] = await Promise.all([VpsApi.summary(), VpsApi.servers()]);
      summary.value = sum;
      servers.value = list;
      try { dashTrend.value = await VpsApi.dashboardTrend(); } catch (_) { dashTrend.value = []; }
      updatedAt.value = new Date().toLocaleTimeString(lang.value === "en" ? "en-US" : "zh-CN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    }
    async function loadDetail(id) {
      detail.value = await VpsApi.server(id);
      trend.value = await VpsApi.history(id, range.value);
      try { monthly.value = await VpsApi.monthlyTraffic(id); } catch (_) { monthly.value = []; }
    }
    async function loadUsers() {
      users.value = await VpsApi.adminUsers();
      try { auditEntries.value = await VpsApi.audit(); } catch (_) { auditEntries.value = []; }
    }
    async function refresh() {
      try {
        if (view.value === "detail" && detail.value) await loadDetail(detail.value.id);
        else if (view.value === "users") await loadUsers();
        else await loadDashboard();
      } catch (error) { showToast(error.message); }
    }

    async function boot() {
      applyTheme();
      try {
        const status = await VpsApi.authStatus();
        authRequired.value = status.auth_required;
        needsSetup.value = Boolean(status.needs_setup);
        needsDeploy.value = Boolean(status.needs_deploy);
        user.value = status.user;
        if (!needsDeploy.value && !needsSetup.value && (!authRequired.value || user.value)) {
          const match = window.location.pathname.match(/^\/servers\/(.+)$/);
          if (match) {
            view.value = "detail";
            await loadDetail(decodeURIComponent(match[1]));
          } else {
            await loadDashboard();
          }
        }
      } catch (error) { showToast(error.message); }
      loading.value = false;
    }

    async function testDeploy() {
      deployError.value = ""; deployBusy.value = true;
      try { await VpsApi.setupTest({ ...deployForm }); showToast("连接成功，可以部署"); }
      catch (error) { deployError.value = "连接失败，请检查地址、账号和密码"; }
      deployBusy.value = false;
    }
    async function submitDeploy() {
      deployError.value = ""; deployBusy.value = true;
      try {
        await VpsApi.setupDeploy({ ...deployForm });
        needsDeploy.value = false;
        const status = await VpsApi.authStatus();
        needsSetup.value = Boolean(status.needs_setup);
        authRequired.value = status.auth_required;
        showToast("部署完成，接下来创建管理员账号");
        if (!needsSetup.value) await loadDashboard();
      } catch (error) { deployError.value = error.message; }
      deployBusy.value = false;
    }
    async function submitAuth() {
      authError.value = "";
      authBusy.value = true;
      try {
        if (needsSetup.value) {
          await VpsApi.register(authForm.username.trim(), authForm.password);
          user.value = await VpsApi.login(authForm.username.trim(), authForm.password);
          needsSetup.value = false;
          authRequired.value = true;
          authForm.password = "";
          view.value = "dashboard";
          await loadDashboard();
          showToast("管理员账号创建成功，欢迎使用");
        } else {
          user.value = await VpsApi.login(authForm.username.trim(), authForm.password);
          authForm.password = "";
          view.value = "dashboard";
          await loadDashboard();
        }
      } catch (error) { authError.value = error.message; }
      authBusy.value = false;
    }
    function logout() {
      VpsApi.setToken("");
      user.value = null;
      view.value = "dashboard";
    }
    window.addEventListener("vps-auth-expired", () => { user.value = null; });

    function openDetail(server) {
      view.value = "detail";
      history.replaceState(null, "", "/servers/" + encodeURIComponent(server.id));
      loadDetail(server.id).catch((e) => showToast(e.message));
    }
    function backToDashboard() {
      view.value = "dashboard";
      history.replaceState(null, "", "/");
      loadDashboard().catch((e) => showToast(e.message));
    }
    function openUsers() {
      view.value = "users";
      loadUsers().catch((e) => showToast(e.message));
    }
    async function changeRange(next) {
      range.value = next;
      if (detail.value) {
        try { trend.value = await VpsApi.history(detail.value.id, next); }
        catch (error) { showToast(error.message); }
      }
    }
    async function createViewer() {
      newUserError.value = "";
      try {
        await VpsApi.adminCreateUser(newUser.username.trim(), newUser.password);
        showToast("已创建查看账号 " + newUser.username.trim());
        newUser.username = ""; newUser.password = "";
        await loadUsers();
      } catch (error) { newUserError.value = error.message; }
    }
    async function changeMyPassword() {
      const current = prompt("请输入当前密码");
      if (!current) return;
      const next = prompt("请输入新密码（至少 8 位）");
      if (!next) return;
      try {
        await VpsApi.changePassword(current, next);
        showToast("密码已修改，下次登录请使用新密码");
      } catch (error) { showToast(error.message); }
    }
    async function resetUserPassword(target) {
      const next = prompt("为 " + target.username + " 设置新密码（至少 8 位）");
      if (!next) return;
      try {
        await VpsApi.adminResetPassword(target.id, next);
        showToast("已重置 " + target.username + " 的密码");
      } catch (error) { showToast(error.message); }
    }
    async function removeUser(target) {
      if (!confirm("确定删除账号 " + target.username + " 吗？")) return;
      try {
        await VpsApi.adminDeleteUser(target.id);
        showToast("已删除账号 " + target.username);
        await loadUsers();
      } catch (error) { showToast(error.message); }
    }
    async function changeRole(target, role) {
      try {
        await VpsApi.setUserRole(target.id, role);
        target.role = role;
        showToast("已将 " + target.username + " 设为" + ROLE_LABEL.value[role]);
      } catch (error) { showToast(error.message); await loadUsers(); }
    }

    function openForm(server) {
      editing.value = server || null;
      formError.value = "";
      Object.assign(form, server ? {
        name: server.name, host: server.host, region: (server.region === '未知' ? '本地' : server.region) || "",
        provider: server.provider || "", notes: server.notes || "",
        tags: (server.tags || []).join(", "),
        expires_at: server.expires_at || "", price: server.price || ""
      } : { name: "", host: "", region: "", provider: "", notes: "", tags: "", expires_at: "", price: "" });
      formDialog.value.showModal();
    }
    function installCommand(serverId, token) {
      const origin = window.location.origin;
      // Install under $HOME so the same command works on Linux and macOS
      // without sudo (/opt and /var/log are not writable on a Mac).
      return 'mkdir -p "$HOME/.vps-agent" && curl -fsSL ' + origin +
        '/agent/vps_agent.py -o "$HOME/.vps-agent/vps_agent.py" && ' +
        "VPS_PANEL_URL='" + origin + "' VPS_AGENT_SERVER_ID='" + serverId +
        "' VPS_AGENT_TOKEN='" + token + "' nohup python3 \"$HOME/.vps-agent/vps_agent.py\" " +
        '> "$HOME/.vps-agent/vps-agent.log" 2>&1 &';
    }
    async function copyDeploy() {
      try {
        await navigator.clipboard.writeText(deployCommand.value);
        showToast("部署命令已复制");
      } catch (_) { showToast("复制失败，请手动选中复制"); }
    }
    function downloadDeploy() {
      const blob = new Blob([deployCommand.value + "\n"], { type: "text/plain" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "vps-agent-deploy.txt";
      a.click();
      URL.revokeObjectURL(a.href);
    }
    async function exportBackup() {
      try {
        const data = await VpsApi.backup();
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "vps-panel-backup-" + new Date().toISOString().slice(0, 10) + ".json";
        a.click();
        URL.revokeObjectURL(a.href);
        showToast("备份已导出");
      } catch (error) { showToast(error.message); }
    }
    async function submitForm() {
      formError.value = "";
      const payload = {
        name: form.name.trim(), host: form.host.trim(),
        notes: form.notes.trim(),
        tags: form.tags.split(",").map((t) => t.trim()).filter(Boolean),
        expires_at: form.expires_at || "", price: form.price.trim()
      };
      if (editing.value) { payload.region = form.region.trim(); payload.provider = form.provider.trim(); }
      try {
        if (editing.value) {
          await VpsApi.updateServer(editing.value.id, payload);
          showToast("服务器配置已更新");
        } else {
          const created = await VpsApi.createServer(payload);
          deployCommand.value = installCommand(created.id, created.agent_token);
          tokenDialog.value.showModal();
          showToast("服务器已添加");
        }
        formDialog.value.close();
        await refresh();
      } catch (error) { formError.value = error.message; }
    }
    const bulkDialog = ref(null);
    const bulkText = ref("");
    const bulkBusy = ref(false);
    async function submitBulk() {
      const lines = bulkText.value.split("\n").map((l) => l.trim()).filter(Boolean);
      if (!lines.length) { showToast("请先粘贴服务器清单"); return; }
      bulkBusy.value = true;
      const commands = [];
      const failures = [];
      for (const line of lines) {
        const parts = line.split(/[,，\t ]+/).filter(Boolean);
        const name = parts[0], host = parts[1], providerName = parts[2] || "";
        if (!name || !host) { failures.push(line + "（格式不对）"); continue; }
        try {
          const created = await VpsApi.createServer({ name, host, provider: providerName, tags: [], notes: "" });
          commands.push("# " + name + " (" + host + ")\n" + installCommand(created.id, created.agent_token));
        } catch (error) { failures.push(name + "：" + error.message); }
      }
      bulkBusy.value = false;
      bulkDialog.value.close();
      bulkText.value = "";
      if (commands.length) {
        deployCommand.value = commands.join("\n\n");
        tokenDialog.value.showModal();
        showToast("已添加 " + commands.length + " 台，部署命令请下载保存");
      }
      if (failures.length) showToast("有 " + failures.length + " 台未添加：" + failures[0]);
      await refresh();
    }
    async function removeServer(server) {
      if (!window.confirm("确定删除“" + server.name + "”（" + server.host + "）吗？此操作不可撤销。")) return;
      try {
        await VpsApi.deleteServer(server.id);
        showToast("服务器记录已删除");
        if (view.value === "detail") backToDashboard(); else await refresh();
      } catch (error) { showToast(error.message); }
    }
    const rotateDialog = ref(null);
    const rotateTarget = ref(null);
    const rotatePassword = ref("");
    const rotateError = ref("");
    const rotateBusy = ref(false);
    function rotateToken(server) {
      // Only opens the confirmation dialog; nothing is reset yet.
      rotateTarget.value = server;
      rotatePassword.value = "";
      rotateError.value = "";
      rotateDialog.value.showModal();
    }
    async function confirmRotate() {
      rotateError.value = "";
      rotateBusy.value = true;
      try {
        const result = await VpsApi.rotateAgentToken(
          rotateTarget.value.id, rotatePassword.value);
        rotateDialog.value.close();
        rotatePassword.value = "";
        deployCommand.value = installCommand(rotateTarget.value.id, result.token);
        tokenDialog.value.showModal();
        await refresh();
      } catch (error) { rotateError.value = error.message; }
      rotateBusy.value = false;
    }

    let timer = null;
    onMounted(() => {
      boot();
      timer = setInterval(() => {
        if (!document.hidden && (!authRequired.value || user.value)) refresh();
      }, 30000);
    });
    onUnmounted(() => clearInterval(timer));

    return {
      loading, authRequired, needsSetup, needsDeploy, deployForm, deployError, deployBusy, testDeploy, submitDeploy, user, authMode, authForm, authError, authBusy, theme,
      view, summary, servers, search, statusFilter, providerFilter, tagFilter, allProviders, allTags, expiringSoon, expiryLabel, donut, flagFor, regionLabel, regionSub, datacenterLabel, dashPoints, auditEntries, updatedAt, toast,
      detail, trend, monthly, range, users, newUser, newUserError, bulkDialog, bulkText, bulkBusy, rotateDialog, rotateTarget, rotatePassword, rotateError, rotateBusy, formDialog, tokenDialog, editing, form,
      formError, deployCommand, canWrite, isAdmin, filtered, paged, page, pageCount,
      ROLE_LABEL, STATUS_LABEL, pct, meterClass, fmtDate, chartPoints, chartArea, chartStats, chartHover, chartHoverMove, chartHoverLeave, info, trafficBars,
      THEMES, setTheme, lang, t, setLang, submitAuth, logout, openDetail, backToDashboard, openUsers,
      changeRange, changeRole, createViewer, removeUser, changeMyPassword, resetUserPassword, copyDeploy, downloadDeploy, exportBackup, submitBulk, confirmRotate, openForm, submitForm, removeServer, rotateToken, refresh
    };
  },
  template: `
  <div v-if="loading" class="auth-wrap"><p>加载中…</p></div>

  <div v-else-if="needsDeploy" class="auth-wrap">
    <form class="auth-card" @submit.prevent="submitDeploy">
      <img class="auth-logo" src="/assets/logo.svg" alt="Nexus">
      <h1>首次部署</h1>
      <p>选择面板数据的存储方式。SQLite 临时库开箱即用，适合试用和个人小规模使用；MySQL 适合长期正式部署。</p>
      <label class="deploy-option"><input type="radio" value="sqlite" v-model="deployForm.provider">
        <span><b>SQLite 临时数据库</b><small>单文件存储，无需安装数据库，立即开始</small></span></label>
      <label class="deploy-option"><input type="radio" value="mysql" v-model="deployForm.provider">
        <span><b>MySQL 数据库</b><small>连接你已有的 MySQL 服务，数据更可靠</small></span></label>
      <template v-if="deployForm.provider === 'mysql'">
        <label class="field">主机地址<input class="input" v-model="deployForm.host" required></label>
        <label class="field">端口<input class="input" type="number" v-model.number="deployForm.port" required></label>
        <label class="field">数据库名<input class="input" v-model="deployForm.database" required></label>
        <label class="field">用户名<input class="input" v-model="deployForm.username" required autocomplete="username"></label>
        <label class="field">密码<input class="input" type="password" v-model="deployForm.password" autocomplete="current-password"></label>
        <button type="button" class="btn" :disabled="deployBusy" @click="testDeploy">测试连接</button>
      </template>
      <div v-if="deployError" class="form-error">{{ deployError }}</div>
      <button class="btn primary" :disabled="deployBusy">{{ deployBusy ? '部署中…' : '开始部署' }}</button>
    </form>
  </div>

  <div v-else-if="needsSetup || (authRequired && !user)" class="auth-wrap">
    <div class="auth-card">
      <div class="brand"><img class="brand-mark" src="/assets/logo.svg" alt="Nexus">
        <span><strong>Nexus</strong><small>INFRASTRUCTURE</small></span></div>
      <h1>{{ needsSetup ? t('createAdmin') : t('login') }}</h1>
      <p>{{ needsSetup ? '数据库里还没有管理员，首次使用请先创建管理员账号，之后用它管理你的服务器。'
            : '使用你的账号登录 VPS 管理面板。账号由管理员创建，如需账号请联系管理员。' }}</p>
      <form @submit.prevent="submitAuth">
        <label class="field">用户名
          <input class="input" v-model="authForm.username" required autocomplete="username" placeholder="3-64 位字母、数字、_ . -">
        </label>
        <label class="field">密码
          <input class="input" type="password" v-model="authForm.password" required minlength="8"
                 :autocomplete="authMode === 'login' ? 'current-password' : 'new-password'" placeholder="至少 8 位">
        </label>
        <div v-if="authError" class="form-error">{{ authError }}</div>
        <button class="btn primary" :disabled="authBusy">{{ authBusy ? '请稍候…' : (needsSetup ? '创建管理员并进入面板' : '登录') }}</button>
      </form>
    </div>
  </div>

  <div v-else class="shell">
    <header class="topbar">
      <div class="brand" @click="backToDashboard"><img class="brand-mark" src="/assets/logo.svg" alt="Nexus">
        <span><strong>Nexus</strong><small>INFRASTRUCTURE</small></span></div>
      <nav v-if="theme === 'enterprise'" class="side-menu">
        <button class="side-item" :class="{active: view === 'dashboard'}" @click="backToDashboard">{{ t('overview') }}</button>
        <button class="side-item" :class="{active: view === 'detail'}" @click="backToDashboard">{{ t('servers') }}</button>
        <button v-if="isAdmin" class="side-item" :class="{active: view === 'users'}" @click="openUsers">{{ t('usersAudit') }}</button>
      </nav>
      <button class="btn" @click="refresh">↻ {{ t('refresh') }}</button>
      <button v-if="isAdmin" class="btn" :class="{active: view === 'users'}" @click="openUsers">{{ t('userMgmt') }}</button>
      <select class="input" style="width:auto;padding:8px 10px" :value="theme" @change="setTheme($event.target.value)" :aria-label="t('switchTheme')">
        <option v-for="th in THEMES" :key="th.id" :value="th.id">🎨 {{ t('theme_' + th.id) }}</option>
      </select>
      <select class="input" style="width:auto;padding:8px 10px" :value="lang" @change="setLang($event.target.value)" :aria-label="t('switchLang')">
        <option value="zh">中文</option>
        <option value="en">English</option>
      </select>
      <div v-if="user" class="user-chip">
        <span>{{ user.username }}</span>
        <span class="role-badge" :class="user.role">{{ ROLE_LABEL[user.role] }}</span>
        <button class="btn small" @click="logout">{{ t('logout') }}</button>
      </div>
    </header>

    <!-- dashboard -->
    <template v-if="view === 'dashboard'">
      <div class="page-head">
        <div><h1>{{ t('dashboard') }}</h1><p>{{ t('dashboardSub') }}</p></div>
      </div>
      <section class="stats">
        <div class="stat"><div class="label">{{ t('total') }}</div><div class="value">{{ summary.total_servers }}</div></div>
        <div class="stat"><div class="label">{{ t('onlineServers') }}</div><div class="value">{{ summary.online_servers }}</div></div>
        <div class="stat"><div class="label">{{ t('offlineServers') }}</div><div class="value">{{ summary.offline_servers }}</div></div>
        <div class="stat"><div class="label">{{ t('expiring') }}</div><div class="value">{{ expiringSoon }}</div></div>
        <div class="stat"><div class="label">{{ t('avgCpu') }}</div>
          <div class="value">{{ Number(summary.average_cpu_percent).toFixed(1) }}<small>%</small></div>
          <div class="meter"><span :style="{width: summary.average_cpu_percent + '%'}"></span></div></div>
      </section>

      <section class="panel" style="margin-bottom:16px">
        <div class="panel-head"><h2>{{ t('trend') }}</h2>
          <span class="sub">{{ t('trendLegend') }}</span></div>
        <svg viewBox="0 0 600 110" preserveAspectRatio="none" style="width:100%;height:130px;display:block">
          <line x1="0" y1="27" x2="600" y2="27" class="chart-grid"/><line x1="0" y1="55" x2="600" y2="55" class="chart-grid"/><line x1="0" y1="82" x2="600" y2="82" class="chart-grid"/>
          <polyline class="chart-line line-violet" :points="dashPoints('cpu_percent', 100)"/>
          <polyline class="chart-line line-blue" :points="dashPoints('network_download_mb_s')"/>
          <polyline class="chart-line line-green" :points="dashPoints('network_upload_mb_s')"/>
        </svg>
      </section>
      <section class="panel">
        <div class="panel-head">
          <h2>{{ t('servers') }}</h2>
          <input class="input" v-model="search" type="search" :placeholder="t('searchPh')">
          <select class="input" v-model="statusFilter">
            <option value="all">{{ t('allStatus') }}</option><option value="online">{{ t('online') }}</option>
            <option value="offline">{{ t('offline') }}</option><option value="unknown">{{ t('unknown') }}</option>
          </select>
          <select class="input" v-model="providerFilter" v-if="allProviders.length">
            <option value="all">{{ t('allProviders') }}</option>
            <option v-for="p in allProviders" :key="p" :value="p">{{ p }}</option>
          </select>
          <select class="input" v-model="tagFilter" v-if="allTags.length">
            <option value="all">{{ t('allTags') }}</option>
            <option v-for="tag in allTags" :key="tag" :value="tag">{{ tag }}</option>
          </select>
          <button v-if="canWrite" class="btn" @click="bulkDialog.showModal()">{{ t('bulkAdd') }}</button>
          <button v-if="canWrite" class="btn primary" @click="openForm(null)">{{ t('addServer') }}</button>
        </div>
        <div v-if="!filtered.length" class="empty">{{ t('empty') }}</div>
        <div v-else-if="theme === 'bento'" class="bento-grid">
          <article v-for="s in paged" :key="s.id" class="bento-card clickable" @click="openDetail(s)">
            <header><div><div class="server-name">{{ s.name }}</div><div class="sub">{{ s.host }}</div></div>
              <span class="status" :class="s.status"><i></i>{{ STATUS_LABEL[s.status] }}</span></header>
            <div class="bento-region">{{ regionLabel(s.region) }}</div>
            <div class="donuts">
              <div class="donut-wrap"><div class="donut" :style="{background: donut(s.status === 'online' ? s.metrics.cpu_percent : 0, '#a78bfa')}"><span>{{ s.status === 'online' ? Math.round(s.metrics.cpu_percent) + '%' : '—' }}</span></div><label>CPU</label></div>
              <div class="donut-wrap"><div class="donut" :style="{background: donut(s.status === 'online' ? pct(s.metrics.memory_used_gb, s.metrics.memory_total_gb) : 0, '#38bdf8')}"><span>{{ s.status === 'online' ? Math.round(pct(s.metrics.memory_used_gb, s.metrics.memory_total_gb)) + '%' : '—' }}</span></div><label>{{ t('memory') }}</label></div>
              <div class="donut-wrap"><div class="donut" :style="{background: donut(s.status === 'online' ? pct(s.metrics.disk_used_gb, s.metrics.disk_total_gb) : 0, '#34d399')}"><span>{{ s.status === 'online' ? Math.round(pct(s.metrics.disk_used_gb, s.metrics.disk_total_gb)) + '%' : '—' }}</span></div><label>{{ t('disk') }}</label></div>
            </div>
            <footer><span class="sub">{{ s.cpu_cores }} vCPU · {{ s.metrics.memory_total_gb.toFixed(1) }} GB · {{ s.metrics.disk_total_gb.toFixed(1) }} GB</span>
              <span class="sub expiry" v-if="s.expires_at">⏰ {{ expiryLabel(s) }}</span></footer>
            <div class="row-actions" v-if="canWrite" @click.stop>
              <button class="btn small" @click="openForm(s)">{{ t('edit') }}</button>
              <button class="btn small danger" @click="removeServer(s)">{{ t('del') }}</button>
            </div>
          </article>
        </div>
        <div v-else-if="theme === 'terminal'" class="term-list">
          <div v-for="s in paged" :key="s.id" class="term-row clickable" @click="openDetail(s)">
            <span>[{{ s.status === 'online' ? 'OK' : 'DOWN' }}]</span><b>{{ s.name }}</b><span>{{ s.host }}</span>
            <span>CPU {{ s.status === 'online' ? s.metrics.cpu_percent.toFixed(0) + '%' : '--' }}</span>
            <span>MEM {{ s.status === 'online' ? pct(s.metrics.memory_used_gb, s.metrics.memory_total_gb).toFixed(0) + '%' : '--' }}</span>
            <span>{{ regionLabel(s.region) }}</span>
          </div>
        </div>
        <div v-else-if="theme === 'swiss'" class="swiss-list">
          <div v-for="(s, i) in paged" :key="s.id" class="swiss-row clickable" @click="openDetail(s)">
            <span class="swiss-no">{{ String(i + 1).padStart(2, '0') }}</span>
            <div><b>{{ s.name }}</b><div class="sub">{{ s.host }} · {{ regionLabel(s.region) }}</div></div>
            <span>{{ STATUS_LABEL[s.status] }}</span>
            <span>CPU {{ s.status === 'online' ? s.metrics.cpu_percent.toFixed(1) + '%' : '—' }}</span>
            <span>{{ s.cpu_cores }} vCPU / {{ s.metrics.memory_total_gb.toFixed(0) }} GB</span>
          </div>
        </div>
        <div v-else-if="theme === 'minimal'" class="min-list">
          <div v-for="s in paged" :key="s.id" class="min-row clickable" @click="openDetail(s)">
            <span class="status" :class="s.status"><i></i></span>
            <div class="min-main"><b>{{ s.name }}</b><span class="sub">{{ regionLabel(s.region) }}</span></div>
            <span class="sub">{{ s.host }}</span>
            <b>{{ s.status === 'online' ? s.metrics.cpu_percent.toFixed(0) + '%' : '离线' }}</b>
          </div>
        </div>
        <div v-else-if="theme === 'glass' || theme === 'gradient' || theme === 'neumorph'" class="tile-grid">
          <article v-for="s in paged" :key="s.id" class="tile clickable" @click="openDetail(s)">
            <header><b>{{ s.name }}</b><span class="status" :class="s.status"><i></i>{{ STATUS_LABEL[s.status] }}</span></header>
            <div class="sub">{{ s.host }} · {{ regionLabel(s.region) }}</div>
            <div class="tile-metrics">
              <div><label>CPU</label><b>{{ s.status === 'online' ? s.metrics.cpu_percent.toFixed(0) + '%' : '—' }}</b></div>
              <div><label>{{ t('memory') }}</label><b>{{ s.status === 'online' ? pct(s.metrics.memory_used_gb, s.metrics.memory_total_gb).toFixed(0) + '%' : '—' }}</b></div>
              <div><label>{{ t('disk') }}</label><b>{{ s.status === 'online' ? pct(s.metrics.disk_used_gb, s.metrics.disk_total_gb).toFixed(0) + '%' : '—' }}</b></div>
            </div>
            <div class="meter"><span :style="{width: (s.status === 'online' ? s.metrics.cpu_percent : 0) + '%'}"></span></div>
            <footer class="sub">{{ s.cpu_cores }} vCPU · {{ s.metrics.memory_total_gb.toFixed(1) }} GB<span v-if="s.expires_at"> · ⏰ {{ expiryLabel(s) }}</span></footer>
          </article>
        </div>
        <table v-else>
          <thead><tr><th>{{ t('server') }}</th><th>{{ t('status') }}</th><th class="hide-mobile">{{ t('config') }}</th>
            <th>CPU</th><th class="hide-mobile">{{ t('memory') }}</th><th class="hide-mobile">{{ t('disk') }}</th>
            <th class="hide-mobile">{{ t('region') }}</th><th v-if="canWrite"></th></tr></thead>
          <tbody>
            <tr v-for="s in paged" :key="s.id" class="clickable" @click="openDetail(s)">
              <td><div class="server-name">{{ s.name }}</div><div class="sub">{{ s.host }}</div>
                <div class="sub expiry" v-if="s.expires_at">⏰ {{ expiryLabel(s) }}{{ s.price ? ' · ' + s.price : '' }}</div></td>
              <td><span class="status" :class="s.status"><i></i>{{ STATUS_LABEL[s.status] }}</span>
                <div class="sub" v-if="s.status === 'offline'">{{ t('dataAsOf') }} {{ fmtDate(s.metrics.collected_at) }}</div></td>
              <td class="hide-mobile">
                <template v-if="s.cpu_cores > 0"><b>{{ s.cpu_cores }} vCPU</b>
                  <div class="sub">{{ s.cpu_model || 'CPU 型号未知' }}</div>
                  <div class="sub">{{ s.metrics.memory_total_gb.toFixed(1) }} GB · {{ s.metrics.disk_total_gb.toFixed(1) }} GB</div>
                </template>
                <template v-else><b>等待 Agent 上报</b><div class="sub">部署 Agent 后显示硬件信息</div></template>
              </td>
              <td><div class="metric"><div class="line"><b>{{ s.status === 'online' ? s.metrics.cpu_percent.toFixed(1) + '%' : '—' }}</b></div>
                <div class="meter"><span :class="meterClass(s.metrics.cpu_percent)" :style="{width: (s.status === 'online' ? s.metrics.cpu_percent : 0) + '%'}"></span></div></div></td>
              <td class="hide-mobile"><div class="metric">
                <div class="line"><b>{{ s.status === 'online' ? pct(s.metrics.memory_used_gb, s.metrics.memory_total_gb).toFixed(1) + '%' : '—' }}</b>
                <span>{{ s.status === 'online' ? s.metrics.memory_used_gb.toFixed(1) + ' / ' : '' }}{{ s.metrics.memory_total_gb.toFixed(1) }} GB</span></div>
                <div class="meter"><span :class="meterClass(pct(s.metrics.memory_used_gb, s.metrics.memory_total_gb))"
                  :style="{width: (s.status === 'online' ? pct(s.metrics.memory_used_gb, s.metrics.memory_total_gb) : 0) + '%'}"></span></div></div></td>
              <td class="hide-mobile"><div class="metric">
                <div class="line"><b>{{ s.status === 'online' ? pct(s.metrics.disk_used_gb, s.metrics.disk_total_gb).toFixed(1) + '%' : '—' }}</b>
                <span>{{ s.status === 'online' ? s.metrics.disk_used_gb.toFixed(1) + ' / ' : '' }}{{ s.metrics.disk_total_gb.toFixed(1) }} GB</span></div>
                <div class="meter"><span :class="meterClass(pct(s.metrics.disk_used_gb, s.metrics.disk_total_gb))"
                  :style="{width: (s.status === 'online' ? pct(s.metrics.disk_used_gb, s.metrics.disk_total_gb) : 0) + '%'}"></span></div></div></td>
              <td class="hide-mobile">{{ regionLabel(s.region) }}
                <div class="sub" v-if="s.region">{{ regionSub(s.region) }}</div></td>
              <td v-if="canWrite" @click.stop>
                <div class="row-actions">
                  <button class="btn small" @click="openForm(s)">{{ t('edit') }}</button>
                  <button class="btn small danger" @click="removeServer(s)">{{ t('del') }}</button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-if="pageCount > 1" style="display:flex;gap:12px;align-items:center;justify-content:flex-end;padding:12px 20px">
          <span class="sub">{{ t('pageInfo', { n: filtered.length, p: page, c: pageCount }) }}</span>
          <button class="btn small" :disabled="page <= 1" @click="page--">{{ t('prev') }}</button>
          <button class="btn small" :disabled="page >= pageCount" @click="page++">{{ t('next') }}</button>
        </div>
      </section>
      <div class="footer-note"><span>{{ t('footer') }}</span><span>{{ t('updated') }} {{ updatedAt }}</span></div>
    </template>

    <!-- detail -->
    <template v-else-if="view === 'detail' && detail">
      <div class="page-head">
        <button class="btn" @click="backToDashboard">{{ t('back') }}</button>
        <div><h1>{{ detail.name }}</h1>
          <p>{{ detail.host }} · {{ regionLabel(detail.region) }} ·
            <span class="status" :class="detail.status"><i></i>{{ STATUS_LABEL[detail.status] }}</span></p></div>
        <div class="range-group" style="margin-left:auto">
          <button v-for="r in ['1h','6h','24h','7d']" :key="r" class="btn small"
                  :class="{active: range === r}" @click="changeRange(r)">{{ r }}</button>
        </div>
      </div>
      <section class="detail-grid">
        <div class="chart-card"><h3>{{ t('cpuUsage') }}</h3><div class="big">{{ detail.metrics.cpu_percent.toFixed(1) }}%</div>
          <div class="sub">{{ detail.cpu_model || '等待 Agent 上报' }} · {{ detail.cpu_cores || '—' }} 核</div>
          <div class="chart-wrap" @mousemove="chartHoverMove($event, 'cpu', [['cpu_percent','CPU','%']])" @mouseleave="chartHoverLeave"><svg viewBox="0 0 300 110" preserveAspectRatio="none">
            <line x1="0" y1="27" x2="300" y2="27" class="chart-grid"/><line x1="0" y1="55" x2="300" y2="55" class="chart-grid"/><line x1="0" y1="82" x2="300" y2="82" class="chart-grid"/>
            <polygon class="chart-area line-violet" :points="chartArea('cpu_percent', 100)"/>
            <polyline class="chart-line line-violet" :points="chartPoints('cpu_percent', 100)"/></svg><template v-if="chartHover && chartHover.id === 'cpu'"><div class="chart-crosshair" :style="{left: chartHover.xPct + '%'}"></div><div class="chart-tooltip" :style="{left: chartHover.xPct + '%'}"><div class="chart-tooltip-time">{{ chartHover.time }}</div><div v-for="l in chartHover.lines" :key="l.label">{{ l.label }} <b>{{ l.value }}</b></div></div></template></div>
          <div class="sub chart-stats">{{ chartStats('cpu_percent', '%') }}</div></div>
        <div class="chart-card"><h3>{{ t('memory') }}</h3>
          <div class="big">{{ pct(detail.metrics.memory_used_gb, detail.metrics.memory_total_gb).toFixed(1) }}%</div>
          <div class="sub">{{ detail.metrics.memory_used_gb.toFixed(1) }} / {{ detail.metrics.memory_total_gb.toFixed(1) }} GB</div>
          <div class="chart-wrap" @mousemove="chartHoverMove($event, 'memory', [['memory_percent','MEM','%']])" @mouseleave="chartHoverLeave"><svg viewBox="0 0 300 110" preserveAspectRatio="none">
            <line x1="0" y1="27" x2="300" y2="27" class="chart-grid"/><line x1="0" y1="55" x2="300" y2="55" class="chart-grid"/><line x1="0" y1="82" x2="300" y2="82" class="chart-grid"/>
            <polygon class="chart-area line-blue" :points="chartArea('memory_percent', 100)"/>
            <polyline class="chart-line line-blue" :points="chartPoints('memory_percent', 100)"/></svg><template v-if="chartHover && chartHover.id === 'memory'"><div class="chart-crosshair" :style="{left: chartHover.xPct + '%'}"></div><div class="chart-tooltip" :style="{left: chartHover.xPct + '%'}"><div class="chart-tooltip-time">{{ chartHover.time }}</div><div v-for="l in chartHover.lines" :key="l.label">{{ l.label }} <b>{{ l.value }}</b></div></div></template></div>
          <div class="sub chart-stats">{{ chartStats('memory_percent', '%') }}</div></div>
        <div class="chart-card"><h3>{{ t('disk') }}</h3>
          <div class="big">{{ pct(detail.metrics.disk_used_gb, detail.metrics.disk_total_gb).toFixed(1) }}%</div>
          <div class="sub">{{ detail.metrics.disk_used_gb.toFixed(1) }} / {{ detail.metrics.disk_total_gb.toFixed(1) }} GB</div>
          <div class="chart-wrap" @mousemove="chartHoverMove($event, 'disk', [['disk_percent','DISK','%']])" @mouseleave="chartHoverLeave"><svg viewBox="0 0 300 110" preserveAspectRatio="none">
            <line x1="0" y1="27" x2="300" y2="27" class="chart-grid"/><line x1="0" y1="55" x2="300" y2="55" class="chart-grid"/><line x1="0" y1="82" x2="300" y2="82" class="chart-grid"/>
            <polygon class="chart-area line-amber" :points="chartArea('disk_percent', 100)"/>
            <polyline class="chart-line line-amber" :points="chartPoints('disk_percent', 100)"/></svg><template v-if="chartHover && chartHover.id === 'disk'"><div class="chart-crosshair" :style="{left: chartHover.xPct + '%'}"></div><div class="chart-tooltip" :style="{left: chartHover.xPct + '%'}"><div class="chart-tooltip-time">{{ chartHover.time }}</div><div v-for="l in chartHover.lines" :key="l.label">{{ l.label }} <b>{{ l.value }}</b></div></div></template></div>
          <div class="sub chart-stats">{{ chartStats('disk_percent', '%') }}</div></div>
        <div class="chart-card"><h3>{{ t('network') }}</h3>
          <div class="big">↑ {{ detail.metrics.network_upload_mb_s.toFixed(2) }} <small>MB/s</small></div>
          <div class="sub">↓ {{ detail.metrics.network_download_mb_s.toFixed(2) }} MB/s</div>
          <div class="chart-wrap" @mousemove="chartHoverMove($event, 'network', [['network_download_mb_s','↓',' MB/s'],['network_upload_mb_s','↑',' MB/s']])" @mouseleave="chartHoverLeave"><svg viewBox="0 0 300 110" preserveAspectRatio="none">
            <line x1="0" y1="27" x2="300" y2="27" class="chart-grid"/><line x1="0" y1="55" x2="300" y2="55" class="chart-grid"/><line x1="0" y1="82" x2="300" y2="82" class="chart-grid"/>
            <polygon class="chart-area line-blue" :points="chartArea('network_download_mb_s')"/>
            <polyline class="chart-line line-green" :points="chartPoints('network_upload_mb_s')"/>
            <polyline class="chart-line line-blue" :points="chartPoints('network_download_mb_s')"/></svg><template v-if="chartHover && chartHover.id === 'network'"><div class="chart-crosshair" :style="{left: chartHover.xPct + '%'}"></div><div class="chart-tooltip" :style="{left: chartHover.xPct + '%'}"><div class="chart-tooltip-time">{{ chartHover.time }}</div><div v-for="l in chartHover.lines" :key="l.label">{{ l.label }} <b>{{ l.value }}</b></div></div></template></div>
          <div class="sub chart-stats">↓ {{ chartStats('network_download_mb_s', ' MB/s') }}</div></div>
        <div class="chart-card"><h3>{{ t('load1') }}</h3>
          <div class="big">{{ info('load1') }}</div>
          <div class="sub">{{ detail.cpu_cores || '—' }} 核 · 负载低于核数即健康</div>
          <div class="chart-wrap" @mousemove="chartHoverMove($event, 'load', [['load1','Load','']])" @mouseleave="chartHoverLeave"><svg viewBox="0 0 300 110" preserveAspectRatio="none">
            <line x1="0" y1="27" x2="300" y2="27" class="chart-grid"/><line x1="0" y1="55" x2="300" y2="55" class="chart-grid"/><line x1="0" y1="82" x2="300" y2="82" class="chart-grid"/>
            <polygon class="chart-area line-green" :points="chartArea('load1')"/>
            <polyline class="chart-line line-green" :points="chartPoints('load1')"/></svg><template v-if="chartHover && chartHover.id === 'load'"><div class="chart-crosshair" :style="{left: chartHover.xPct + '%'}"></div><div class="chart-tooltip" :style="{left: chartHover.xPct + '%'}"><div class="chart-tooltip-time">{{ chartHover.time }}</div><div v-for="l in chartHover.lines" :key="l.label">{{ l.label }} <b>{{ l.value }}</b></div></div></template></div>
          <div class="sub chart-stats">{{ chartStats('load1', '') }}</div></div>
        <div class="chart-card"><h3>{{ t('memoryUsed') }}</h3>
          <div class="big">{{ detail.metrics.memory_used_gb.toFixed(2) }} <small>GB</small></div>
          <div class="sub">总量 {{ detail.metrics.memory_total_gb.toFixed(1) }} GB</div>
          <div class="chart-wrap" @mousemove="chartHoverMove($event, 'memused', [['memory_used_gb','MEM',' GB']])" @mouseleave="chartHoverLeave"><svg viewBox="0 0 300 110" preserveAspectRatio="none">
            <line x1="0" y1="27" x2="300" y2="27" class="chart-grid"/><line x1="0" y1="55" x2="300" y2="55" class="chart-grid"/><line x1="0" y1="82" x2="300" y2="82" class="chart-grid"/>
            <polygon class="chart-area line-blue" :points="chartArea('memory_used_gb')"/>
            <polyline class="chart-line line-blue" :points="chartPoints('memory_used_gb')"/></svg><template v-if="chartHover && chartHover.id === 'memused'"><div class="chart-crosshair" :style="{left: chartHover.xPct + '%'}"></div><div class="chart-tooltip" :style="{left: chartHover.xPct + '%'}"><div class="chart-tooltip-time">{{ chartHover.time }}</div><div v-for="l in chartHover.lines" :key="l.label">{{ l.label }} <b>{{ l.value }}</b></div></div></template></div>
          <div class="sub chart-stats">{{ chartStats('memory_used_gb', ' GB') }}</div></div>
        <div class="chart-card" style="grid-column: span 2"><h3>{{ t('monthlyTraffic') }}</h3>
          <div class="big" v-if="monthly.length">↓ {{ monthly[monthly.length-1].download_gb }} <small>GB 本月</small></div>
          <div class="big" v-else>—</div>
          <div class="sub">蓝=下载 · 绿=上传（按天累计计数，从今天开始记录）</div>
          <svg viewBox="0 0 600 150" preserveAspectRatio="none" style="width:100%;height:150px">
            <line x1="0" y1="40" x2="600" y2="40" class="chart-grid"/><line x1="0" y1="80" x2="600" y2="80" class="chart-grid"/><line x1="0" y1="120" x2="600" y2="120" class="chart-grid"/>
            <g v-for="b in trafficBars()" :key="b.month">
              <rect :x="b.x" :y="130 - b.downH" :width="b.w" :height="b.downH" rx="3" class="bar-down"><title>{{ b.month }} 下载 {{ b.down }} GB</title></rect>
              <rect :x="b.x + b.w + 3" :y="130 - b.upH" :width="b.w" :height="b.upH" rx="3" class="bar-up"><title>{{ b.month }} 上传 {{ b.up }} GB</title></rect>
              <text :x="b.x + b.w" y="146" text-anchor="middle" class="bar-label">{{ b.month }}</text>
            </g>
          </svg>
          <div class="sub chart-stats" v-if="!monthly.length">暂无足够数据，明天起显示每月增量</div></div>
      </section>
      <section class="mini-grid">
        <div class="mini-card"><span>系统负载</span><b>{{ info('load1') }} / {{ info('load5') }} / {{ info('load15') }}</b><small>1 / 5 / 15 分钟</small></div>
        <div class="mini-card"><span>进程数</span><b>{{ info('processes') }}</b><small>正在运行</small></div>
        <div class="mini-card"><span>Swap</span><b>{{ info('swap_used_gb', 0) }} / {{ info('swap_total_gb', 0) }} GB</b><small>交换空间</small></div>
        <div class="mini-card"><span>累计流量</span><b>↓ {{ info('network_rx_gb', 0) }} GB</b><small>↑ {{ info('network_tx_gb', 0) }} GB（开机以来）</small></div>
        <div class="mini-card"><span>可用内存</span><b>{{ info('memory_available_gb') }} GB</b><small>缓存 {{ info('memory_cached_gb') }} GB</small></div>
        <div class="mini-card"><span>Agent 版本</span><b>{{ detail.agent_info && detail.agent_info.hostname ? '已上报' : '旧版 Agent' }}</b><small>{{ info('hostname', '升级 Agent 后显示更多信息') }}</small></div>
      </section>
      <section class="panel">
        <div class="panel-head"><h2>{{ t('instanceInfo') }}</h2>
          <span class="sub" v-if="trend.source === 'simulated'">趋势为演示模拟数据</span>
          <span class="sub" v-else-if="trend.source === 'empty'">该时间范围暂无 Agent 采样记录</span>
          <button v-if="canWrite" class="btn small" @click="openForm(detail)">{{ t('edit') }}</button>
          <button v-if="canWrite" class="btn small" @click="rotateToken(detail)">{{ t('resetToken') }}</button>
          <button v-if="canWrite" class="btn small danger" @click="removeServer(detail)">{{ t('del') }}</button>
        </div>
        <div class="info-list">
          <div><div class="k">公网 IP</div><div class="v">{{ detail.host }}</div></div>
          <div><div class="k">机房位置</div><div class="v">🏢 {{ datacenterLabel(detail.region) }}</div></div>
          <div><div class="k">区域</div><div class="v">{{ detail.region ? regionLabel(detail.region) : '—' }}</div></div>
          <div v-if="detail.provider"><div class="k">服务商</div><div class="v">{{ detail.provider }}</div></div>
          <div><div class="k">操作系统</div><div class="v">{{ detail.operating_system || '等待 Agent 上报' }}</div></div>
          <div><div class="k">CPU 型号</div><div class="v">{{ detail.cpu_model || '等待 Agent 上报' }}</div></div>
          <div><div class="k">运行时间</div><div class="v">{{ detail.uptime }}</div></div>
          <div v-if="detail.tags.length"><div class="k">标签</div><div class="v">{{ detail.tags.join(', ') }}</div></div>
          <div v-if="detail.notes"><div class="k">备注</div><div class="v">{{ detail.notes }}</div></div>
          <div><div class="k">创建时间</div><div class="v">{{ fmtDate(detail.created_at) }}</div></div>
          <div v-if="detail.expires_at"><div class="k">到期时间</div><div class="v">{{ expiryLabel(detail) }}</div></div>
          <div v-if="detail.price"><div class="k">价格</div><div class="v">{{ detail.price }}</div></div>
          <div><div class="k">主机名</div><div class="v">{{ info('hostname') }}</div></div>
          <div><div class="k">架构</div><div class="v">{{ info('arch') }}</div></div>
          <div><div class="k">内核</div><div class="v">{{ info('kernel') }}</div></div>
          <div v-if="detail.agent_info && detail.agent_info.interfaces && detail.agent_info.interfaces.length"><div class="k">网卡</div><div class="v">{{ detail.agent_info.interfaces.join(', ') }}</div></div>
          <div><div class="k">Python</div><div class="v">{{ info('python') }}</div></div>
          <div><div class="k">数据采集于</div><div class="v">{{ fmtDate(detail.metrics.collected_at) }}</div></div>
        </div>
      </section>
    </template>

    <!-- admin users -->
    <template v-else-if="view === 'users'">
      <div class="page-head"><div><h1>{{ t('usersTitle') }}</h1>
        <p>{{ t('usersSub') }}</p></div></div>
      <section class="panel"><div class="panel-head"><h2>{{ t('createViewerTitle') }}</h2></div>
        <form @submit.prevent="createViewer" style="display:flex;gap:12px;flex-wrap:wrap;padding:18px 20px;align-items:end">
          <label class="field" style="flex:1;min-width:160px">{{ t('username') }}
            <input class="input" v-model="newUser.username" required :placeholder="t('usernamePh')"></label>
          <label class="field" style="flex:1;min-width:160px">{{ t('initPassword') }}
            <input class="input" type="text" v-model="newUser.password" required minlength="8" :placeholder="t('initPasswordPh')"></label>
          <button class="btn primary">{{ t('createViewer') }}</button>
          <div v-if="newUserError" class="form-error" style="flex-basis:100%">{{ newUserError }}</div>
          <p class="sub" style="flex-basis:100%;margin:0">{{ t('viewerOnly') }}</p>
        </form>
      </section>
      <section class="panel">
        <table>
          <thead><tr><th>{{ t('user') }}</th><th>{{ t('role') }}</th><th>{{ t('registeredAt') }}</th><th>{{ t('assignRole') }}</th><th>{{ t('actions') }}</th></tr></thead>
          <tbody>
            <tr v-for="u in users" :key="u.id">
              <td><b>{{ u.username }}</b><span class="sub" v-if="user && u.id === user.id">{{ t('you') }}</span></td>
              <td><span class="role-badge" :class="u.role">{{ ROLE_LABEL[u.role] }}</span></td>
              <td class="sub">{{ fmtDate(u.created_at) }}</td>
              <td>
                <select class="input" style="width:auto;padding:7px 10px" :value="u.role"
                        :disabled="user && u.id === user.id"
                        @change="changeRole(u, $event.target.value)">
                  <option value="viewer">{{ t('roleViewer') }}</option>
                  <option value="operator">{{ t('roleOperator') }}</option>
                  <option value="admin">{{ t('roleAdmin') }}</option>
                </select>
              </td>
              <td>
                <button class="btn small" @click="resetUserPassword(u)">{{ t('resetPassword') }}</button>
                <button v-if="user && u.id !== user.id" class="btn danger small" @click="removeUser(u)">{{ t('del') }}</button>
              </td>
            </tr>
          </tbody>
        </table>
      </section>
      <section class="panel" style="margin-top:16px">
        <div class="panel-head"><h2>{{ t('auditLog') }}</h2><button class="btn small" @click="exportBackup">{{ t('exportBackup') }}</button></div>
        <div v-if="!auditEntries.length" class="empty">{{ t('noRecords') }}</div>
        <table v-else>
          <thead><tr><th>{{ t('time') }}</th><th>{{ t('actor') }}</th><th>{{ t('action') }}</th><th>{{ t('target') }}</th></tr></thead>
          <tbody>
            <tr v-for="(entry, i) in auditEntries.slice(0, 50)" :key="i">
              <td class="sub">{{ fmtDate(entry.at) }}</td>
              <td><b>{{ entry.actor }}</b></td>
              <td>{{ entry.action }}</td>
              <td class="sub">{{ entry.target }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </template>
  </div>

  <dialog ref="formDialog"><div class="dialog-body">
    <h2>{{ editing ? '编辑服务器' : '添加服务器' }}</h2><p class="hint" v-if="editing">公网 IP、所在地区、服务商为身份信息，不可修改。</p>
    <form @submit.prevent="submitForm">
      <label class="field">服务器名称 *<input class="input" v-model="form.name" required maxlength="100"></label>
      <label class="field">公网 IP *<input class="input" v-model="form.host" required maxlength="255" placeholder="例如 203.0.113.10" :disabled="!!editing"></label>
      <template v-if="editing">
        <label class="field">所在地区<input class="input" v-model="form.region" maxlength="100" disabled></label>
        <label class="field">服务商<input class="input" v-model="form.provider" maxlength="100" disabled></label>
      </template>
      <label class="field">标签（逗号分隔）<input class="input" v-model="form.tags" placeholder="production, edge"></label>
      <div style="display:flex;gap:12px">
        <label class="field" style="flex:1">到期日期<input class="input" type="date" v-model="form.expires_at"></label>
        <label class="field" style="flex:1">价格<input class="input" v-model="form.price" maxlength="64" placeholder="如 $10.60/年"></label>
      </div>
      <label class="field">备注<textarea class="input" v-model="form.notes" maxlength="2000" rows="3"></textarea></label>
      <div v-if="formError" class="form-error">{{ formError }}</div>
      <div class="dialog-actions">
        <button type="button" class="btn" @click="formDialog.close()">取消</button>
        <button class="btn primary">{{ editing ? '保存修改' : '添加服务器' }}</button>
      </div>
    </form>
  </div></dialog>

  <dialog ref="tokenDialog"><div class="dialog-body">
    <h2>Agent 部署命令</h2>
    <p class="sub" style="margin-bottom:12px">在目标服务器上粘贴执行即可（自动下载 Agent 并后台运行）。Token 仅展示一次，请下载保存：</p>
    <textarea class="input command" readonly v-model="deployCommand" rows="6"></textarea>
    <div class="dialog-actions">
      <button class="btn" @click="copyDeploy">复制命令</button>
      <button class="btn" @click="downloadDeploy">下载保存</button>
      <button class="btn primary" @click="tokenDialog.close(); deployCommand = ''">我已保存</button>
    </div>
  </div></dialog>

  <!-- audit log is rendered inside users view via section below -->

  <dialog ref="bulkDialog"><div class="dialog-body">
    <h2>批量添加服务器</h2>
    <p class="sub" style="margin-bottom:12px">每行一台，格式：名称 IP 服务商（服务商可省略，空格或逗号分隔）。添加后生成全部部署命令，可一次下载。</p>
    <textarea class="input command" v-model="bulkText" rows="8"
      placeholder="tokyo-1 203.0.113.10 AkileCloud&#10;tokyo-2 203.0.113.11 AkileCloud"></textarea>
    <div class="dialog-actions">
      <button class="btn" @click="bulkDialog.close()">取消</button>
      <button class="btn primary" :disabled="bulkBusy" @click="submitBulk">{{ bulkBusy ? '添加中…' : '批量添加' }}</button>
    </div>
  </div></dialog>

  <dialog ref="rotateDialog"><div class="dialog-body">
    <h2>重置 Agent Token</h2>
    <p class="sub" style="margin-bottom:12px">
      重置后「{{ rotateTarget ? rotateTarget.name : '' }}」当前 Token 立即失效，
      必须把新部署命令执行到该服务器才能恢复上报。确认无误后输入你的账号密码：
    </p>
    <form @submit.prevent="confirmRotate">
      <label class="field">当前账号密码
        <input class="input" type="password" v-model="rotatePassword" required
               autocomplete="current-password" placeholder="输入密码确认重置"></label>
      <div v-if="rotateError" class="form-error">{{ rotateError }}</div>
      <div class="dialog-actions">
        <button type="button" class="btn" @click="rotateDialog.close()">取消</button>
        <button class="btn danger" :disabled="rotateBusy">{{ rotateBusy ? '重置中…' : '确认重置' }}</button>
      </div>
    </form>
  </div></dialog>

  <div class="toast" :class="{show: toast}">{{ toast }}</div>
  `
});

app.mount("#app");
