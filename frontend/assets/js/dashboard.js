"use strict";

// Nexus VPS panel — Vue 3 single-page app (no build step).
const { createApp, ref, reactive, computed, onMounted, onUnmounted } = Vue;

const I18N = {
  zh: {
    overview:"总览", servers:"服务器", usersAudit:"用户与审计", refresh:"刷新", userMgmt:"用户管理", navMonitors:"监控",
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
    assignRole:"分配权限", actions:"操作", auditLog:"操作审计日志", noRecords:"暂无记录", auditCatAll:"全部", auditCatLogin:"登录", auditCatServer:"服务器", auditCatUser:"用户", auditCatSecurity:"安全", auditCatMonitor:"监控", auditCatOther:"其他", auditPageInfo:"第 {p} / {c} 页，共 {n} 条",
    time:"时间", actor:"操作者", action:"操作", target:"对象", resetPassword:"重置密码", you:"（你）",
    login:"登录面板", createAdmin:"创建管理员账号", password:"密码",
    theme_system:"跟随系统", theme_glass:"深色玻璃", theme_minimal:"浅色极简", theme_terminal:"终端黑客", theme_bento:"Bento 卡片",
    theme_enterprise:"企业后台", theme_neumorph:"拟态柔和", theme_gradient:"渐变活力", theme_swiss:"瑞士蓝图",
    demoHint:"演示模式：账号 demo / 密码 demo1234（只读）", updateAvailable:"有新版本 {v}", toastMonitorAdded:"探活已添加", toastMonitorDeleted:"探活已删除", toastPingAdded:"心跳监测已添加", toastPingDeleted:"心跳监测已删除", toastPingCopied:"Ping 地址已复制", monitors:"服务探活", monitorEmpty:"暂无探活目标，添加一个网站或端口开始监控", monitorName:"名称", type:"类型", monitorTarget:"目标", monitorInterval:"间隔（分钟）", addMonitor:"添加探活", monitorUp:"正常", monitorDown:"故障", latency:"延迟", lastChecked:"最后检查", pingChecks:"心跳监测", pingCheckSub:"定时任务超时未上报时告警", pingEmpty:"暂无心跳监测", pingPeriod:"周期（分钟）", addPingCheck:"添加监测", copyPingUrl:"复制 Ping 地址", lastPing:"最后上报", neverPinged:"从未上报", pingOk:"正常", pingOverdue:"已超时", pingWaiting:"等待首次上报", monitorHelp:"面板每隔间隔时间主动访问一次目标：HTTP 填网址（如 https://example.com/health），TCP 填 IP:端口（如 1.2.3.4:22）。故障和恢复都会告警，可用率按最近 100 次检查计算。", pingHelp:"给定时任务用：创建后复制 Ping 地址，在脚本或 cron 任务末尾 curl 一下报平安（如 curl -fsS <Ping 地址>）；超过周期没报到就告警。", summaryMonitors:"探活正常 {ok}/{total}", summaryPings:"心跳正常 {ok}/{total}", uptime:"可用率", heroSub:"个人服务器监控面板", hero1:"全部服务器状态一屏总览", hero2:"Agent 心跳上报，离线告警直达", hero3:"双因素认证，审计日志全记录", switchTheme:"切换主题", switchLang:"切换语言", viewerOnly:"该账号只能查看，不能修改或删除任何服务器。", roleViewer:"查看者（只读）", roleOperator:"操作员（可管理服务器）", roleAdmin:"管理员（全部权限）", exportBackup:"导出备份", usernamePh:"3-64 位字母、数字、_ . -", initPasswordPh:"至少 8 位，创建后告诉对方",
    loading:"加载中…", pleaseWait:"请稍候…", cancel:"取消", confirmBtn:"确定", modalPasswordTitle:"验证密码", modalDangerTitle:"请确认", saveChanges:"保存修改",
    deployTitle:"首次部署", deploySub:"选择面板数据的存储方式。SQLite 临时库开箱即用，适合试用和个人小规模使用；MySQL 适合长期正式部署。",
    deploySqlite:"SQLite 临时数据库", deploySqliteSub:"单文件存储，无需安装数据库，立即开始",
    deployMysql:"MySQL 数据库", deployMysqlSub:"连接你已有的 MySQL 服务，数据更可靠",
    dbHost:"主机地址", dbPort:"端口", dbName:"数据库名", testConn:"测试连接", startDeploy:"开始部署", deploying:"部署中…",
    setupSub:"数据库里还没有管理员，首次使用请先创建管理员账号，之后用它管理你的服务器。",
    loginSub:"使用你的账号登录 VPS 管理面板。账号由管理员创建，如需账号请联系管理员。",
    createAdminEnter:"创建管理员并进入面板", loginBtn:"登录", passwordPh:"至少 8 位",
    editServer:"编辑服务器", addServerTitle:"添加服务器", identityHint:"公网 IP、所在地区、服务商为身份信息，不可修改。",
    serverName:"服务器名称", publicIp:"公网 IP", publicIpPh:"例如 203.0.113.10", area:"所在地区", provider:"服务商",
    tagsLabel:"标签（逗号分隔）", expiresDate:"到期日期", price:"价格", pricePh:"如 $10.60/年", notes:"备注",
    bulkTitle:"批量添加服务器", bulkSub:"每行一台，格式：名称 IP 服务商（服务商可省略，空格或逗号分隔）。添加后生成全部部署命令，可一次下载。",
    bulkBtn:"批量添加", bulkBusy:"添加中…",
    tokenTitle:"Agent 部署命令", tokenSub:"在目标服务器上粘贴执行即可（自动下载 Agent 并后台运行）。Token 仅展示一次，请下载保存：",
    copyCmd:"复制命令", downloadSave:"下载保存", savedIt:"我已保存",
    rotateTitle:"重置 Agent Token", rotateSub:"重置后「{name}」当前 Token 立即失效，必须把新部署命令执行到该服务器才能恢复上报。确认无误后输入你的账号密码：",
    currentPassword:"当前账号密码", rotatePasswordPh:"输入密码确认重置", confirmRotate:"确认重置", rotating:"重置中…",
    groupView:"分组", flatView:"平铺", ungrouped:"未分组", groupCount:"{n} 台",
    upgradeAgent:"升级 Agent",
    toastGenericFail:"操作没有成功，请稍后再试", toastConnOk:"连接成功，可以部署", toastConnFail:"连接失败，请检查地址、账号和密码",
    toastDeployDone:"部署完成，接下来创建管理员账号", toastAdminCreated:"管理员账号创建成功，欢迎使用",
    toastViewerCreated:"已创建查看账号 {name}", toastPasswordChanged:"密码已修改，下次登录请使用新密码",
    toastPasswordReset:"已重置 {name} 的密码", toastUserDeleted:"已删除账号 {name}", toastRoleSet:"已将 {name} 设为{role}",
    toastCopied:"部署命令已复制", toastCopyFail:"复制失败，请手动选中复制", toastBackupDone:"备份已导出",
    toastServerUpdated:"服务器配置已更新", toastServerAdded:"服务器已添加",
    toastBulkEmpty:"请先粘贴服务器清单", toastBulkBadFormat:"（格式不对）",
    toastBulkAdded:"已添加 {n} 台，部署命令请下载保存", toastBulkFailed:"有 {n} 台未添加：{first}",
    toastServerDeleted:"服务器记录已删除", toastUpgradeQueued:"已下发升级指令，Agent 下次心跳时自动升级",
    promptCurrentPassword:"请输入当前密码", promptNewPassword:"请输入新密码（至少 8 位）",
    promptResetPassword:"为 {name} 设置新密码（至少 8 位）", confirmDeleteUser:"确定删除账号 {name} 吗？",
    confirmDeleteServer:"确定删除“{name}”（{host}）吗？此操作不可撤销。",
    cpuUnknown:"CPU 型号未知", deployAgentHint:"部署 Agent 后显示硬件信息",
    sysLoad:"系统负载", minutes:"1 / 5 / 15 分钟", processes:"进程数", running:"正在运行",
    swapLabel:"交换空间", trafficTotal:"累计流量", sinceBoot:"（开机以来）", memAvailable:"可用内存", cached:"缓存",
    agentVersion:"Agent 版本", agentReported:"已上报", agentOld:"旧版 Agent", agentUpgradeHint:"升级 Agent 后显示更多信息",
    trendSimulated:"趋势为演示模拟数据", trendEmpty:"该时间范围暂无 Agent 采样记录",
    infoPublicIp:"公网 IP", infoDatacenter:"机房位置", infoRegion:"区域", infoOs:"操作系统", infoCpuModel:"CPU 型号",
    infoUptime:"运行时间", infoTags:"标签", infoNotes:"备注", infoCreated:"创建时间", infoExpires:"到期时间",
    infoHostname:"主机名", infoArch:"架构", infoKernel:"内核", infoInterfaces:"网卡", infoCollected:"数据采集于",
    totpCode:"双因素验证码", totpCodePh:"6 位动态码", totpNeeded:"该账号已绑定双因素认证，请输入动态码", totpWrong:"动态码不正确，请重新输入",
    totpTitle:"双因素认证（TOTP）", totpOn:"已绑定，登录时需要动态码", totpOff:"未绑定，绑定后登录需额外输入动态码",
    totpBind:"开始绑定", totpSecretHint:"用验证器 App 扫描二维码链接或手动输入密钥，然后填动态码确认：",
    totpConfirm:"确认绑定", totpUnbind:"解绑", totpBound:"双因素认证已绑定", totpUnbound:"双因素认证已解绑",
    apiTokenTitle:"只读 API Token", apiTokenSub:"给外部系统调用 GET 接口，写操作会被拒绝。Token 只在生成时展示一次。",
    apiTokenName:"名称", apiTokenCreate:"生成 Token", apiTokenCreated:"Token 已生成，请立即保存（只展示一次）",
    apiTokenRevoke:"撤销", apiTokenRevoked:"API Token 已撤销", lastUsed:"最后使用", neverUsed:"从未使用",
    alertSettingsTitle:"告警设置", alertSettingsSub:"从下拉框选择要配置的告警渠道，填好后保存立即生效；未选中的已配置渠道不会被清空。发送测试会先保存当前填写，再向所有已配置渠道发一条测试消息。",
    alertChannelPick:"告警渠道", alertChannelNone:"不启用", alertConfigured:"已配置",
    alertChannelWecomRobot:"企业微信机器人", alertChannelDingtalkRobot:"钉钉机器人", alertChannelFeishuRobot:"飞书机器人", alertChannelEmailSmtp:"邮件（SMTP）",
    alertChannelPickHelp:"只显示所选渠道的配置；选「不启用」不会清空已配置的渠道，要停用某渠道请选中它并清空地址后保存",
    alertWebhook:"通用 Webhook 地址", alertWecom:"企业微信机器人 Webhook", alertDingtalk:"钉钉机器人 Webhook", alertFeishu:"飞书机器人 Webhook",
    smtpHost:"SMTP 服务器", smtpPort:"SMTP 端口", smtpUser:"SMTP 用户名", smtpPassword:"SMTP 密码", emailTo:"收件邮箱",
    smtpPasswordPh:"留空表示不修改", smtpPasswordSetPh:"已设置，留空表示不修改",
    alertWebhookHelp:'告警时向该地址 POST JSON {"text":"..."}，可接自建中转服务',
    alertRobotHelp:"在群里添加机器人后复制的地址，告警会发到群里",
    smtpHelp:"发邮件用的邮箱服务，如 smtp.qq.com；不用邮件告警就全部留空",
    smtpPortHelp:"常用 465（SSL），部分邮箱用 587",
    smtpUserHelp:"发件邮箱地址，如 you@qq.com",
    smtpPasswordHelp:"填邮箱的授权码，不是登录密码（在邮箱设置里生成）",
    emailToHelp:"告警邮件发到这个邮箱",
    cpuThresholdHelp:"CPU 使用率超过这个百分比时告警",
    diskThresholdHelp:"磁盘使用率超过这个百分比时告警",
    expiryDaysHelp:"服务器到期前几天开始提醒续费",
    cpuThreshold:"CPU 告警阈值 %", diskThreshold:"磁盘告警阈值 %", expiryDaysLabel:"到期提前告警（天）",
    saveAlertSettings:"保存告警设置", sendTestAlert:"发送测试告警", toastAlertSaved:"告警设置已保存",
    toastAlertTestOk:"测试告警全部发送成功", toastAlertTestPartial:"测试告警部分失败，详情见下方", toastAlertTestNone:"还没有配置任何告警渠道",
    alertChannelWebhook:"通用 Webhook", alertChannelWecom:"企业微信", alertChannelDingtalk:"钉钉", alertChannelFeishu:"飞书", alertChannelEmail:"邮件",
    alertTestOk:"成功", alertTestFail:"失败",
    exportCsv:"导出 CSV", notesPh:"支持 Markdown：# 标题、**粗体**、- 列表、[链接](https://…)、`代码`", dragHint:"拖拽卡片可排序", toastOrderSaved:"顺序已保存"

  },
  en: {
    overview:"Overview", servers:"Servers", usersAudit:"Users & Audit", refresh:"Refresh", userMgmt:"Users", navMonitors:"Monitors",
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
    assignRole:"Assign role", actions:"Actions", auditLog:"Audit Log", noRecords:"No records", auditCatAll:"All", auditCatLogin:"Login", auditCatServer:"Servers", auditCatUser:"Users", auditCatSecurity:"Security", auditCatMonitor:"Monitoring", auditCatOther:"Other", auditPageInfo:"Page {p} / {c}, {n} entries",
    time:"Time", actor:"Actor", action:"Action", target:"Target", resetPassword:"Reset password", you:"(you)",
    login:"Log In", createAdmin:"Create Admin Account", password:"Password",
    theme_system:"Follow system", theme_glass:"Dark Glass", theme_minimal:"Light Minimal", theme_terminal:"Terminal", theme_bento:"Bento Cards",
    theme_enterprise:"Enterprise", theme_neumorph:"Neumorphism", theme_gradient:"Gradient", theme_swiss:"Swiss Blueprint",
    demoHint:"Demo mode: user demo / password demo1234 (read-only)", updateAvailable:"Update {v} available", toastMonitorAdded:"Monitor added", toastMonitorDeleted:"Monitor deleted", toastPingAdded:"Check added", toastPingDeleted:"Check deleted", toastPingCopied:"Ping URL copied", monitors:"Service Monitors", monitorEmpty:"No monitors yet. Add a website or port to start.", monitorName:"Name", type:"Type", monitorTarget:"Target", monitorInterval:"Interval (min)", addMonitor:"Add Monitor", monitorUp:"Up", monitorDown:"Down", latency:"Latency", lastChecked:"Last checked", pingChecks:"Heartbeat Checks", pingCheckSub:"Alert when a scheduled job stops reporting", pingEmpty:"No heartbeat checks yet", pingPeriod:"Period (min)", addPingCheck:"Add Check", copyPingUrl:"Copy Ping URL", lastPing:"Last ping", neverPinged:"Never pinged", pingOk:"OK", pingOverdue:"Overdue", pingWaiting:"Waiting for first ping", monitorHelp:"The panel probes each target every interval: use a URL for HTTP (e.g. https://example.com/health) or IP:port for TCP (e.g. 1.2.3.4:22). Failures and recoveries both alert; uptime is based on the last 100 checks.", pingHelp:"For scheduled jobs: create a check, copy its Ping URL, and curl it at the end of your script or cron job (e.g. curl -fsS <Ping URL>) to report in. No report within the period triggers an alert.", summaryMonitors:"Monitors up {ok}/{total}", summaryPings:"Heartbeats OK {ok}/{total}", uptime:"Uptime", heroSub:"Personal server monitoring panel", hero1:"All your servers at a glance", hero2:"Agent heartbeat with offline alerts", hero3:"Two-factor auth and full audit log", switchTheme:"Switch theme", switchLang:"Switch language", viewerOnly:"This account can only view; it cannot modify or delete servers.", roleViewer:"Viewer (read-only)", roleOperator:"Operator (manage servers)", roleAdmin:"Admin (full access)", exportBackup:"Export backup", usernamePh:"3-64 letters, digits, _ . -", initPasswordPh:"At least 8 characters; share it with them",
    loading:"Loading…", pleaseWait:"Please wait…", cancel:"Cancel", confirmBtn:"Confirm", modalPasswordTitle:"Verify password", modalDangerTitle:"Please confirm", saveChanges:"Save changes",
    deployTitle:"First-time setup", deploySub:"Choose how panel data is stored. SQLite works out of the box for trials and small personal use; MySQL suits long-term production.",
    deploySqlite:"SQLite (temporary)", deploySqliteSub:"Single-file storage, no database to install, start instantly",
    deployMysql:"MySQL database", deployMysqlSub:"Connect to your existing MySQL service for more reliable data",
    dbHost:"Host", dbPort:"Port", dbName:"Database name", testConn:"Test connection", startDeploy:"Start setup", deploying:"Setting up…",
    setupSub:"No admin exists in the database yet. Create the admin account first, then use it to manage your servers.",
    loginSub:"Log in to the VPS panel with your account. Accounts are created by an admin; contact your admin if you need one.",
    createAdminEnter:"Create admin and enter panel", loginBtn:"Log in", passwordPh:"At least 8 characters",
    editServer:"Edit server", addServerTitle:"Add server", identityHint:"Public IP, region and provider are identity fields and cannot be changed.",
    serverName:"Server name", publicIp:"Public IP", publicIpPh:"e.g. 203.0.113.10", area:"Region", provider:"Provider",
    tagsLabel:"Tags (comma-separated)", expiresDate:"Expiry date", price:"Price", pricePh:"e.g. $10.60/yr", notes:"Notes",
    bulkTitle:"Bulk add servers", bulkSub:"One per line: name IP provider (provider optional, space or comma separated). Deploy commands for all are generated for one download.",
    bulkBtn:"Bulk add", bulkBusy:"Adding…",
    tokenTitle:"Agent deploy command", tokenSub:"Paste and run it on the target server (downloads the Agent and runs it in the background). The token is shown once; download and save it:",
    copyCmd:"Copy command", downloadSave:"Download", savedIt:"Saved",
    rotateTitle:"Reset Agent token", rotateSub:"Resetting immediately invalidates the current token for “{name}”. You must run the new deploy command on that server to restore reporting. Enter your account password to confirm:",
    currentPassword:"Current account password", rotatePasswordPh:"Enter password to confirm reset", confirmRotate:"Confirm reset", rotating:"Resetting…",
    groupView:"Grouped", flatView:"Flat", ungrouped:"Ungrouped", groupCount:"{n} servers",
    upgradeAgent:"Upgrade Agent",
    toastGenericFail:"Something went wrong, please try again later", toastConnOk:"Connection OK, ready to set up", toastConnFail:"Connection failed; check host, username and password",
    toastDeployDone:"Setup complete; next, create the admin account", toastAdminCreated:"Admin account created, welcome",
    toastViewerCreated:"Viewer account {name} created", toastPasswordChanged:"Password changed; use the new password next login",
    toastPasswordReset:"Password reset for {name}", toastUserDeleted:"Account {name} deleted", toastRoleSet:"{name} is now {role}",
    toastCopied:"Deploy command copied", toastCopyFail:"Copy failed; select and copy manually", toastBackupDone:"Backup exported",
    toastServerUpdated:"Server configuration updated", toastServerAdded:"Server added",
    toastBulkEmpty:"Paste the server list first", toastBulkBadFormat:" (bad format)",
    toastBulkAdded:"Added {n} servers; download the deploy commands", toastBulkFailed:"{n} servers not added: {first}",
    toastServerDeleted:"Server record deleted", toastUpgradeQueued:"Upgrade queued; the Agent will self-update on its next heartbeat",
    promptCurrentPassword:"Enter your current password", promptNewPassword:"Enter a new password (at least 8 characters)",
    promptResetPassword:"Set a new password for {name} (at least 8 characters)", confirmDeleteUser:"Delete account {name}?",
    confirmDeleteServer:"Delete “{name}” ({host})? This cannot be undone.",
    cpuUnknown:"CPU model unknown", deployAgentHint:"Hardware info appears after the Agent is deployed",
    sysLoad:"System load", minutes:"1 / 5 / 15 min", processes:"Processes", running:"Running",
    swapLabel:"Swap space", trafficTotal:"Total traffic", sinceBoot:"(since boot)", memAvailable:"Available memory", cached:"Cached",
    agentVersion:"Agent version", agentReported:"Reported", agentOld:"Old Agent", agentUpgradeHint:"Upgrade the Agent for more info",
    trendSimulated:"Trend is simulated demo data", trendEmpty:"No Agent samples in this range",
    infoPublicIp:"Public IP", infoDatacenter:"Datacenter", infoRegion:"Region", infoOs:"Operating system", infoCpuModel:"CPU model",
    infoUptime:"Uptime", infoTags:"Tags", infoNotes:"Notes", infoCreated:"Created", infoExpires:"Expires",
    infoHostname:"Hostname", infoArch:"Architecture", infoKernel:"Kernel", infoInterfaces:"Interfaces", infoCollected:"Collected at",
    totpCode:"Two-factor code", totpCodePh:"6-digit code", totpNeeded:"This account has 2FA enabled; enter the code", totpWrong:"Incorrect code, please retry",
    totpTitle:"Two-factor auth (TOTP)", totpOn:"Enabled; a code is required at login", totpOff:"Not enabled; bind to require a code at login",
    totpBind:"Start binding", totpSecretHint:"Add the otpauth link or secret to your authenticator app, then confirm with a code:",
    totpConfirm:"Confirm", totpUnbind:"Unbind", totpBound:"Two-factor auth enabled", totpUnbound:"Two-factor auth disabled",
    apiTokenTitle:"Read-only API tokens", apiTokenSub:"For external systems calling GET endpoints; writes are rejected. Shown once at creation.",
    apiTokenName:"Name", apiTokenCreate:"Create token", apiTokenCreated:"Token created; save it now (shown once)",
    apiTokenRevoke:"Revoke", apiTokenRevoked:"API token revoked", lastUsed:"Last used", neverUsed:"Never used",
    alertSettingsTitle:"Alert Settings", alertSettingsSub:"Pick a channel from the dropdown and fill in its settings; changes apply immediately on save. Configured channels you do not select are kept. Sending a test first saves the current form, then posts a test message to every configured channel.",
    alertChannelPick:"Alert channel", alertChannelNone:"Disabled", alertConfigured:"configured",
    alertChannelWecomRobot:"WeCom robot", alertChannelDingtalkRobot:"DingTalk robot", alertChannelFeishuRobot:"Feishu robot", alertChannelEmailSmtp:"Email (SMTP)",
    alertChannelPickHelp:"Only the selected channel is shown. Choosing Disabled does not clear configured channels; to turn one off, select it, clear its address, and save",
    alertWebhook:"Generic webhook URL", alertWecom:"WeCom robot webhook", alertDingtalk:"DingTalk robot webhook", alertFeishu:"Feishu robot webhook",
    smtpHost:"SMTP host", smtpPort:"SMTP port", smtpUser:"SMTP username", smtpPassword:"SMTP password", emailTo:"Recipient email",
    smtpPasswordPh:"Leave blank to keep unchanged", smtpPasswordSetPh:"Set; leave blank to keep unchanged",
    alertWebhookHelp:'Alerts POST JSON {"text":"..."} to this URL; use with your own relay',
    alertRobotHelp:"The URL copied after adding a robot to a group chat; alerts go to that group",
    smtpHelp:"Mail service for sending email, e.g. smtp.qq.com; leave all SMTP fields blank if unused",
    smtpPortHelp:"Usually 465 (SSL); some providers use 587",
    smtpUserHelp:"Sender email address, e.g. you@qq.com",
    smtpPasswordHelp:"Use the mailbox app authorization code, not your login password",
    emailToHelp:"Alert emails are sent to this address",
    cpuThresholdHelp:"Alert when CPU usage exceeds this percentage",
    diskThresholdHelp:"Alert when disk usage exceeds this percentage",
    expiryDaysHelp:"Start reminding this many days before a server expires",
    cpuThreshold:"CPU alert threshold %", diskThreshold:"Disk alert threshold %", expiryDaysLabel:"Expiry warning (days ahead)",
    saveAlertSettings:"Save alert settings", sendTestAlert:"Send test alert", toastAlertSaved:"Alert settings saved",
    toastAlertTestOk:"Test alert delivered to all channels", toastAlertTestPartial:"Some test alerts failed; see details below", toastAlertTestNone:"No alert channel configured yet",
    alertChannelWebhook:"Webhook", alertChannelWecom:"WeCom", alertChannelDingtalk:"DingTalk", alertChannelFeishu:"Feishu", alertChannelEmail:"Email",
    alertTestOk:"OK", alertTestFail:"Failed",
    exportCsv:"Export CSV", notesPh:"Markdown supported: # heading, **bold**, - list, [link](https://…), `code`", dragHint:"Drag cards to reorder", toastOrderSaved:"Order saved"

  }
};

const app = createApp({
  setup() {
    const loading = ref(true);
    const authRequired = ref(false);
    const needsSetup = ref(false);
    const needsDeploy = ref(false);
    const demoMode = ref(false);
    const versionInfo = ref(null);
    const deployForm = reactive({ provider: "sqlite", host: "127.0.0.1", port: 3306, database: "vps_panel", username: "", password: "" });
    const deployError = ref("");
    const deployBusy = ref(false);
    const user = ref(null);
    const authMode = ref("login"); // login | register
    const authForm = reactive({ username: "", password: "", totp: "" });
    const needsTotp = ref(false);
    const totpEnabled = ref(false);
    const totpSetup = ref(null);
    const totpQrSvg = computed(() => {
      if (!totpSetup.value || typeof qrcode !== "function") return "";
      try {
        const qr = qrcode(0, "M");
        qr.addData(totpSetup.value.otpauth_uri);
        qr.make();
        return qr.createSvgTag({ cellSize: 5, margin: 12, scalable: true });
      } catch (_) { return ""; }
    }); // {secret, otpauth_uri}
    const totpCode = ref("");
    const apiTokens = ref([]);
    const alertForm = reactive({ webhook_url: "", wecom_url: "", dingtalk_url: "", feishu_url: "",
      smtp_host: "", smtp_port: 465, smtp_user: "", smtp_password: "", email_to: "",
      cpu_percent: 90, disk_percent: 90, expiry_days: 7 });
    const hasSmtpPassword = ref(false);
    const alertChannel = ref("none");
    const alertBusy = ref(false);
    const alertTestResults = ref(null);
    const apiTokenName = ref("");
    const newApiToken = ref("");
    const authError = ref("");
    const authBusy = ref(false);
    const THEMES = [
      { id: "system", label: "跟随系统" },
      { id: "glass", label: "深色玻璃" }, { id: "minimal", label: "浅色极简" },
      { id: "terminal", label: "终端黑客" }, { id: "bento", label: "Bento 卡片" },
      { id: "enterprise", label: "企业后台" }, { id: "neumorph", label: "拟态柔和" },
      { id: "gradient", label: "渐变活力" }, { id: "swiss", label: "瑞士蓝图" }
    ];
    const savedTheme = localStorage.getItem("vps-panel-theme");
    const theme = ref(THEMES.some((x) => x.id === savedTheme) ? savedTheme : "glass");
    const systemDark = ref(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
    const effectiveTheme = computed(() =>
      theme.value === "system" ? (systemDark.value ? "glass" : "minimal") : theme.value);
    if (window.matchMedia) {
      const colorSchemeQuery = window.matchMedia("(prefers-color-scheme: dark)");
      const onSchemeChange = (e) => {
        systemDark.value = e.matches;
        if (theme.value === "system") applyTheme();
      };
      if (colorSchemeQuery.addEventListener) colorSchemeQuery.addEventListener("change", onSchemeChange);
      else if (colorSchemeQuery.addListener) colorSchemeQuery.addListener(onSchemeChange);
    }
    const lang = ref(localStorage.getItem("vps-panel-lang") === "en" ? "en" : "zh");
    function t(key, vars) {
      let s = (I18N[lang.value] && I18N[lang.value][key]) || I18N.zh[key] || key;
      if (vars) for (const k in vars) s = s.split("{" + k + "}").join(vars[k]);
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
    const auditCategory = ref("all");
    const auditPage = ref(1);
    const auditTotal = ref(0);
    const auditCategories = ref({});
    const AUDIT_PAGE_SIZE = 20;
    const auditPageCount = computed(() =>
      Math.max(1, Math.ceil(auditTotal.value / AUDIT_PAGE_SIZE)));
    const AUDIT_CATS = ["all", "login", "server", "user", "security", "monitor", "other"];
    const monitors = ref([]);
    const pingChecks = ref([]);
    const monitorForm = reactive({ name: "", type: "http", target: "", interval_minutes: 5 });
    const pingForm = reactive({ name: "", period_minutes: 60 });
    const monitorStats = computed(() => ({
      ok: monitors.value.filter((m) => m.status === "up").length,
      total: monitors.value.length,
      down: monitors.value.filter((m) => m.status === "down").length
    }));
    const pingStats = computed(() => ({
      ok: pingChecks.value.filter((c) => c.status === "ok").length,
      total: pingChecks.value.length,
      overdue: pingChecks.value.filter((c) => c.status === "overdue").length
    }));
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
    const form = reactive({ name: "", host: "", region: "", provider: "", notes: "", tags: "", expires_at: "", price: "", monthly_quota_gb: 0 });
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
    const groupMode = ref(localStorage.getItem("vps-panel-group") === "1");
    function setGroupMode(v) {
      groupMode.value = Boolean(v);
      localStorage.setItem("vps-panel-group", groupMode.value ? "1" : "0");
    }
    const grouped = computed(() => {
      const groups = new Map();
      for (const s of filtered.value) {
        const tags = (s.tags && s.tags.length) ? s.tags : [null];
        for (const tag of tags) {
          if (!groups.has(tag)) groups.set(tag, []);
          groups.get(tag).push(s);
        }
      }
      return [...groups.entries()]
        .sort((a, b) => (a[0] === null) - (b[0] === null) || String(a[0]).localeCompare(String(b[0])))
        .map(([tag, list]) => ({ tag, label: tag || t("ungrouped"), servers: list }));
    });
    async function upgradeAgent(server) {
      try {
        await VpsApi.upgradeAgent(server.id);
        showToast(t("toastUpgradeQueued"));
      } catch (error) { showToast(error.message); }
    }
    const filtered = computed(() => servers.value.filter((s) => {
      const q = search.value.trim().toLowerCase();
      const matchQ = !q || (s.name + " " + s.host).toLowerCase().includes(q);
      const matchS = statusFilter.value === "all" || s.status === statusFilter.value;
      const matchP = providerFilter.value === "all" || (s.provider || "") === providerFilter.value;
      const matchT = tagFilter.value === "all" || (s.tags || []).includes(tagFilter.value);
      return matchQ && matchS && matchP && matchT;
    }));

    function showToast(message) {
      if (message && lang.value === "zh" && !/[\u4e00-\u9fff]/.test(message)) {
        message = t("toastGenericFail");
      }
      toast.value = message;
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => { toast.value = ""; }, 2800);
    }
    function applyTheme() {
      document.documentElement.dataset.theme = effectiveTheme.value;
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
    async function loadMonitors() {
      try { monitors.value = await VpsApi.monitors(); } catch (_) { monitors.value = []; }
      try { pingChecks.value = await VpsApi.pingChecks(); } catch (_) { pingChecks.value = []; }
      updatedAt.value = new Date().toLocaleTimeString(lang.value === "en" ? "en-US" : "zh-CN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    }
    async function loadDetail(id) {
      detail.value = await VpsApi.server(id);
      trend.value = await VpsApi.history(id, range.value);
      try { monthly.value = await VpsApi.monthlyTraffic(id); } catch (_) { monthly.value = []; }
    }
    async function loadAudit() {
      try {
        const body = await VpsApi.audit(auditPage.value, AUDIT_PAGE_SIZE, auditCategory.value);
        auditEntries.value = body.items || [];
        auditTotal.value = body.total || 0;
        auditCategories.value = body.categories || {};
        if (auditPage.value > auditPageCount.value) {
          auditPage.value = auditPageCount.value;
          if (auditTotal.value) return loadAudit();
        }
      } catch (_) { auditEntries.value = []; auditTotal.value = 0; }
    }
    function changeAuditCategory(value) {
      auditCategory.value = value;
      auditPage.value = 1;
      loadAudit();
    }
    function auditGoPage(delta) {
      const next = auditPage.value + delta;
      if (next < 1 || next > auditPageCount.value) return;
      auditPage.value = next;
      loadAudit();
    }
    async function loadUsers() {
      users.value = await VpsApi.adminUsers();
      await loadAudit();
      try { totpEnabled.value = (await VpsApi.totpStatus()).enabled; } catch (_) {}
      try { apiTokens.value = await VpsApi.apiTokens(); } catch (_) { apiTokens.value = []; }
      if (isAdmin.value) {
        try {
          const s = await VpsApi.alertSettings();
          Object.assign(alertForm, s, { smtp_password: "" });
          hasSmtpPassword.value = !!s.has_smtp_password;
          alertChannel.value = ["webhook", "wecom", "dingtalk", "feishu", "email"]
            .find((c) => alertChannelConfigured(c)) || "none";
        } catch (_) {}
      }
    }
    async function startTotpBind() {
      try { totpSetup.value = await VpsApi.totpSetup(); totpCode.value = ""; }
      catch (error) { showToast(error.message); }
    }
    async function confirmTotpBind() {
      try {
        await VpsApi.totpEnable(totpCode.value.trim());
        totpSetup.value = null; totpEnabled.value = true;
        if (user.value) user.value.totp_enabled = true;
        showToast(t("totpBound"));
      } catch (error) { showToast(error.message === "totp" ? t("totpNeeded") : error.message); }
    }

    const modal = reactive({ open: false, title: "", message: "", input: null, value: "", confirmText: "", danger: false });
    let modalResolve = null;
    function openModal(options) {
      modal.title = options.title || "";
      modal.message = options.message || "";
      modal.input = options.input || null;
      modal.value = "";
      modal.confirmText = options.confirmText || t("confirmBtn");
      modal.danger = !!options.danger;
      modal.open = true;
      return new Promise((resolve) => { modalResolve = resolve; });
    }
    function closeModal(result) {
      modal.open = false;
      const resolve = modalResolve; modalResolve = null;
      if (resolve) resolve(result);
    }
    function submitModal() { closeModal(modal.input ? modal.value : true); }
    function askPassword(message) {
      return openModal({ title: t("modalPasswordTitle"), message, input: "password" });
    }
    function askConfirm(message, confirmText) {
      return openModal({ title: t("modalDangerTitle"), message, confirmText, danger: true });
    }
    async function unbindTotp() {
      const password = await askPassword(t("promptCurrentPassword"));
      if (!password) return;
      try {
        await VpsApi.totpDisable(password);
        totpEnabled.value = false;
        if (user.value) user.value.totp_enabled = false;
        showToast(t("totpUnbound"));
      } catch (error) { showToast(error.message); }
    }
    async function createApiToken() {
      try {
        const created = await VpsApi.createApiToken(apiTokenName.value.trim() || "API Token");
        newApiToken.value = created.token;
        apiTokenName.value = "";
        showToast(t("apiTokenCreated"));
        await loadUsers();
      } catch (error) { showToast(error.message); }
    }
    async function revokeApiToken(token) {
      if (!(await askConfirm(t("apiTokenRevoke") + " " + token.name + "?", t("apiTokenRevoke")))) return;
      try { await VpsApi.revokeApiToken(token.id); showToast(t("apiTokenRevoked")); await loadUsers(); }
      catch (error) { showToast(error.message); }
    }
    function alertChannelConfigured(channel) {
      if (channel === "webhook") return !!alertForm.webhook_url.trim();
      if (channel === "wecom") return !!alertForm.wecom_url.trim();
      if (channel === "dingtalk") return !!alertForm.dingtalk_url.trim();
      if (channel === "feishu") return !!alertForm.feishu_url.trim();
      if (channel === "email") return !!(alertForm.smtp_host.trim() && alertForm.email_to.trim());
      return false;
    }
    function alertPayload() {
      return { webhook_url: alertForm.webhook_url.trim(), wecom_url: alertForm.wecom_url.trim(),
        dingtalk_url: alertForm.dingtalk_url.trim(), feishu_url: alertForm.feishu_url.trim(),
        smtp_host: alertForm.smtp_host.trim(), smtp_port: Number(alertForm.smtp_port) || 465,
        smtp_user: alertForm.smtp_user.trim(), smtp_password: alertForm.smtp_password,
        email_to: alertForm.email_to.trim(),
        cpu_percent: Number(alertForm.cpu_percent) || 90,
        disk_percent: Number(alertForm.disk_percent) || 90,
        expiry_days: Number(alertForm.expiry_days) || 0 };
    }
    async function persistAlertSettings() {
      const saved = await VpsApi.saveAlertSettings(alertPayload());
      hasSmtpPassword.value = !!saved.has_smtp_password;
      alertForm.smtp_password = "";
      return saved;
    }
    async function saveAlertSettings() {
      alertBusy.value = true;
      try { await persistAlertSettings(); showToast(t("toastAlertSaved")); }
      catch (error) { showToast(error.message); }
      alertBusy.value = false;
    }
    async function testAlertSettings() {
      alertBusy.value = true;
      try {
        await persistAlertSettings();
        const body = await VpsApi.testAlertSettings();
        alertTestResults.value = body.results || {};
        const values = Object.values(alertTestResults.value);
        if (!values.length) showToast(t("toastAlertTestNone"));
        else if (values.every((r) => r.ok)) showToast(t("toastAlertTestOk"));
        else showToast(t("toastAlertTestPartial"));
      } catch (error) { showToast(error.message); }
      alertBusy.value = false;
    }
    function alertChannelLabel(channel) {
      return t("alertChannel" + channel[0].toUpperCase() + channel.slice(1));
    }
    async function exportHistoryCsv() {
      if (!detail.value) return;
      try {
        const csv = await VpsApi.historyCsv(detail.value.id, range.value);
        const blob = new Blob([csv], { type: "text/csv" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = detail.value.id + "-history-" + range.value + ".csv";
        a.click();
        URL.revokeObjectURL(a.href);
      } catch (error) { showToast(error.message); }
    }
    async function addMonitor() {
      try {
        await VpsApi.createMonitor({
          name: monitorForm.name.trim(), type: monitorForm.type,
          target: monitorForm.target.trim(),
          interval_minutes: Number(monitorForm.interval_minutes) || 5 });
        monitorForm.name = ""; monitorForm.target = "";
        showToast(t("toastMonitorAdded"));
        await loadMonitors();
      } catch (error) { showToast(error.message); }
    }
    async function removeMonitor(monitor) {
      try {
        await VpsApi.deleteMonitor(monitor.id);
        showToast(t("toastMonitorDeleted"));
        await loadMonitors();
      } catch (error) { showToast(error.message); }
    }
    async function addPingCheck() {
      try {
        await VpsApi.createPingCheck({
          name: pingForm.name.trim(),
          period_minutes: Number(pingForm.period_minutes) || 60 });
        pingForm.name = "";
        showToast(t("toastPingAdded"));
        await loadMonitors();
      } catch (error) { showToast(error.message); }
    }
    async function removePingCheck(check) {
      try {
        await VpsApi.deletePingCheck(check.id);
        showToast(t("toastPingDeleted"));
        await loadMonitors();
      } catch (error) { showToast(error.message); }
    }
    async function copyPingUrl(check) {
      try {
        await navigator.clipboard.writeText(window.location.origin + check.ping_path);
        showToast(t("toastPingCopied"));
      } catch (_) { showToast(t("toastCopyFail")); }
    }
    async function refresh() {
      try {
        if (view.value === "detail" && detail.value) await loadDetail(detail.value.id);
        else if (view.value === "users") await loadUsers();
        else if (view.value === "monitors") await loadMonitors();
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
        demoMode.value = Boolean(status.demo);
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
      if (user.value || !authRequired.value) VpsApi.version().then((v) => { versionInfo.value = v; }).catch(() => {});
    }

    async function testDeploy() {
      deployError.value = ""; deployBusy.value = true;
      try { await VpsApi.setupTest({ ...deployForm }); showToast(t("toastConnOk")); }
      catch (error) { deployError.value = t("toastConnFail"); }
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
        showToast(t("toastDeployDone"));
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
          showToast(t("toastAdminCreated"));
        } else {
          user.value = await VpsApi.login(
            authForm.username.trim(), authForm.password, authForm.totp.trim());
          authForm.password = ""; authForm.totp = ""; needsTotp.value = false;
          view.value = "dashboard";
          await loadDashboard();
        }
      } catch (error) {
        if (error.message === "totp" || error.message === "totp-wrong") {
          needsTotp.value = true;
          authError.value = t(error.message === "totp-wrong" ? "totpWrong" : "totpNeeded");
        } else authError.value = error.message;
      }
      authBusy.value = false;
    }
    function logout() {
      VpsApi.setToken("");
      user.value = null;
      view.value = "dashboard";
    }
    window.addEventListener("vps-auth-expired", () => { user.value = null; });


    function escapeHtml(s) {
      return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
    }
    function renderMarkdown(src) {
      const BT = "\x60";
      const inline = (line) => {
        const codes = [];
        let s = escapeHtml(line).replace(new RegExp(BT + "([^" + BT + "]+)" + BT, "g"), (m, c) => {
          codes.push("<code>" + c + "</code>");
          return "\x00" + (codes.length - 1) + "\x00";
        });
        s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+|mailto:[^\s)]+)\)/g,
          '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
        s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
        s = s.replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>");
        return s.replace(/\x00(\d+)\x00/g, (m, i) => codes[Number(i)] || "");
      };
      const lines = String(src || "").split(/\r?\n/);
      const out = [];
      let list = null, para = [], fence = null;
      const flushPara = () => { if (para.length) { out.push("<p>" + para.map(inline).join("<br>") + "</p>"); para = []; } };
      const flushList = () => { if (list) { out.push("</" + list + ">"); list = null; } };
      for (const raw of lines) {
        const line = raw.trimEnd();
        if (fence !== null) {
          if (line.trim().startsWith(BT + BT + BT)) { out.push("<pre><code>" + escapeHtml(fence.join("\n")) + "</code></pre>"); fence = null; }
          else fence.push(raw);
          continue;
        }
        if (line.trim().startsWith(BT + BT + BT)) { flushPara(); flushList(); fence = []; continue; }
        const h = line.match(/^(#{1,6})\s+(.*)$/);
        const ul = line.match(/^\s*[-*+]\s+(.*)$/);
        const ol = line.match(/^\s*\d+[.)]\s+(.*)$/);
        if (h) { flushPara(); flushList(); const n = h[1].length; out.push("<h" + n + ">" + inline(h[2]) + "</h" + n + ">"); }
        else if (ul || ol) {
          flushPara();
          const kind = ul ? "ul" : "ol";
          if (list !== kind) { flushList(); list = kind; out.push("<" + kind + ">"); }
          out.push("<li>" + inline((ul || ol)[1]) + "</li>");
        } else if (!line.trim()) { flushPara(); flushList(); }
        else if (/^\s*(-{3,}|\*{3,})\s*$/.test(line)) { flushPara(); flushList(); out.push("<hr>"); }
        else { flushList(); para.push(line.trim()); }
      }
      if (fence !== null) out.push("<pre><code>" + escapeHtml(fence.join("\n")) + "</code></pre>");
      flushPara(); flushList();
      return out.join("");
    }

    const dragId = ref(null);
    const dragOverId = ref(null);
    let suppressClickUntil = 0;
    function onDragStart(event, server) {
      if (!canWrite.value || groupMode.value) return;
      dragId.value = server.id;
      if (event.dataTransfer) {
        event.dataTransfer.effectAllowed = "move";
        try { event.dataTransfer.setData("text/plain", server.id); } catch (_) {}
      }
    }
    function onDragOver(event, server) {
      if (!dragId.value || dragId.value === server.id) return;
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = "move";
      dragOverId.value = server.id;
    }
    async function onDrop(event, target) {
      event.preventDefault();
      const sourceId = dragId.value;
      dragId.value = null; dragOverId.value = null;
      if (!sourceId || sourceId === target.id) return;
      suppressClickUntil = Date.now() + 300;
      const list = [...servers.value];
      const from = list.findIndex((s) => s.id === sourceId);
      const to = list.findIndex((s) => s.id === target.id);
      if (from < 0 || to < 0) return;
      const [moved] = list.splice(from, 1);
      list.splice(to, 0, moved);
      const previous = servers.value;
      servers.value = list;
      try {
        await VpsApi.reorderServers(list.map((s) => s.id));
        showToast(t("toastOrderSaved"));
      } catch (error) {
        servers.value = previous;
        showToast(error.message);
      }
    }
    function onDragEnd() { dragId.value = null; dragOverId.value = null; }

    function openDetail(server) {
      if (Date.now() < suppressClickUntil) return;
      view.value = "detail";
      history.replaceState(null, "", "/servers/" + encodeURIComponent(server.id));
      loadDetail(server.id).catch((e) => showToast(e.message));
    }
    function backToDashboard() {
      view.value = "dashboard";
      history.replaceState(null, "", "/");
      loadDashboard().catch((e) => showToast(e.message));
    }
    function openMonitors() {
      if (view.value === "monitors") { backToDashboard(); return; }
      view.value = "monitors";
      history.replaceState(null, "", "/");
      loadMonitors().catch((e) => showToast(e.message));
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
        showToast(t("toastViewerCreated", { name: newUser.username.trim() }));
        newUser.username = ""; newUser.password = "";
        await loadUsers();
      } catch (error) { newUserError.value = error.message; }
    }
    async function changeMyPassword() {
      const current = await askPassword(t("promptCurrentPassword"));
      if (!current) return;
      const next = await askPassword(t("promptNewPassword"));
      if (!next) return;
      try {
        await VpsApi.changePassword(current, next);
        showToast(t("toastPasswordChanged"));
      } catch (error) { showToast(error.message); }
    }
    async function resetUserPassword(target) {
      const next = await askPassword(t("promptResetPassword", { name: target.username }));
      if (!next) return;
      try {
        await VpsApi.adminResetPassword(target.id, next);
        showToast(t("toastPasswordReset", { name: target.username }));
      } catch (error) { showToast(error.message); }
    }
    async function removeUser(target) {
      if (!(await askConfirm(t("confirmDeleteUser", { name: target.username }), t("del")))) return;
      try {
        await VpsApi.adminDeleteUser(target.id);
        showToast(t("toastUserDeleted", { name: target.username }));
        await loadUsers();
      } catch (error) { showToast(error.message); }
    }
    async function changeRole(target, role) {
      try {
        await VpsApi.setUserRole(target.id, role);
        target.role = role;
        showToast(t("toastRoleSet", { name: target.username, role: ROLE_LABEL.value[role] }));
      } catch (error) { showToast(error.message); await loadUsers(); }
    }

    function openForm(server) {
      editing.value = server || null;
      formError.value = "";
      Object.assign(form, server ? {
        name: server.name, host: server.host, region: (server.region === '未知' ? '本地' : server.region) || "",
        provider: server.provider || "", notes: server.notes || "",
        tags: (server.tags || []).join(", "),
        expires_at: server.expires_at || "", price: server.price || "", monthly_quota_gb: server.monthly_quota_gb || 0
      } : { name: "", host: "", region: "", provider: "", notes: "", tags: "", expires_at: "", price: "", monthly_quota_gb: 0 });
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
        showToast(t("toastCopied"));
      } catch (_) { showToast(t("toastCopyFail")); }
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
        showToast(t("toastBackupDone"));
      } catch (error) { showToast(error.message); }
    }
    async function submitForm() {
      formError.value = "";
      const payload = {
        name: form.name.trim(), host: form.host.trim(),
        notes: form.notes.trim(),
        tags: form.tags.split(",").map((t) => t.trim()).filter(Boolean),
        expires_at: form.expires_at || "", price: form.price.trim(), monthly_quota_gb: Number(form.monthly_quota_gb) || 0
      };
      if (editing.value) { payload.region = form.region.trim(); payload.provider = form.provider.trim(); }
      try {
        if (editing.value) {
          await VpsApi.updateServer(editing.value.id, payload);
          showToast(t("toastServerUpdated"));
        } else {
          const created = await VpsApi.createServer(payload);
          deployCommand.value = installCommand(created.id, created.agent_token);
          tokenDialog.value.showModal();
          showToast(t("toastServerAdded"));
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
      if (!lines.length) { showToast(t("toastBulkEmpty")); return; }
      bulkBusy.value = true;
      const commands = [];
      const failures = [];
      for (const line of lines) {
        const parts = line.split(/[,，\t ]+/).filter(Boolean);
        const name = parts[0], host = parts[1], providerName = parts[2] || "";
        if (!name || !host) { failures.push(line + t("toastBulkBadFormat")); continue; }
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
        showToast(t("toastBulkAdded", { n: commands.length }));
      }
      if (failures.length) showToast(t("toastBulkFailed", { n: failures.length, first: failures[0] }));
      await refresh();
    }
    async function removeServer(server) {
      if (!(await askConfirm(t("confirmDeleteServer", { name: server.name, host: server.host }), t("del")))) return;
      try {
        await VpsApi.deleteServer(server.id);
        showToast(t("toastServerDeleted"));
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
      loading, authRequired, needsSetup, needsDeploy, demoMode, versionInfo, deployForm, deployError, deployBusy, testDeploy, submitDeploy, user, authMode, authForm, authError, authBusy, theme,
      view, summary, servers, search, statusFilter, providerFilter, tagFilter, allProviders, allTags, expiringSoon, expiryLabel, donut, flagFor, regionLabel, regionSub, datacenterLabel, dashPoints, auditEntries, auditCategory, auditPage, auditTotal, auditCategories, auditPageCount, AUDIT_CATS, changeAuditCategory, auditGoPage, updatedAt, toast,
      detail, trend, monthly, range, users, newUser, newUserError, bulkDialog, bulkText, bulkBusy, modal, closeModal, submitModal, rotateDialog, rotateTarget, rotatePassword, rotateError, rotateBusy, formDialog, tokenDialog, editing, form,
      formError, deployCommand, canWrite, isAdmin, filtered, paged, page, pageCount, groupMode, setGroupMode, grouped, upgradeAgent,
      ROLE_LABEL, STATUS_LABEL, pct, meterClass, fmtDate, chartPoints, chartArea, chartStats, chartHover, chartHoverMove, chartHoverLeave, info, trafficBars,
      THEMES, setTheme, effectiveTheme, renderMarkdown, dragId, dragOverId, onDragStart, onDragOver, onDrop, onDragEnd, lang, t, setLang, submitAuth, logout, openDetail, backToDashboard, openUsers, openMonitors,
      changeRange, changeRole, createViewer, removeUser, changeMyPassword, resetUserPassword, copyDeploy, downloadDeploy, exportBackup, submitBulk, confirmRotate, openForm, submitForm, removeServer, rotateToken, refresh,
      needsTotp, totpEnabled, totpSetup, totpCode, apiTokens, apiTokenName, newApiToken,
      startTotpBind, confirmTotpBind, unbindTotp, totpQrSvg, createApiToken, revokeApiToken, exportHistoryCsv,
      alertForm, hasSmtpPassword, alertChannel, alertChannelConfigured, alertBusy, alertTestResults, saveAlertSettings, testAlertSettings, alertChannelLabel,
      monitors, pingChecks, monitorForm, pingForm, monitorStats, pingStats,
      addMonitor, removeMonitor, addPingCheck, removePingCheck, copyPingUrl
    };
  },
  template: `
  <div v-if="loading" class="auth-wrap"><p>{{ t('loading') }}</p></div>

  <div v-else-if="needsDeploy" class="auth-wrap">
    <form class="auth-card" @submit.prevent="submitDeploy">
      <img class="auth-logo" src="/assets/logo.svg" alt="Nexus">
      <h1>{{ t('deployTitle') }}</h1>
      <p>{{ t('deploySub') }}</p>
      <label class="deploy-option"><input type="radio" value="sqlite" v-model="deployForm.provider">
        <span><b>{{ t('deploySqlite') }}</b><small>{{ t('deploySqliteSub') }}</small></span></label>
      <label class="deploy-option"><input type="radio" value="mysql" v-model="deployForm.provider">
        <span><b>{{ t('deployMysql') }}</b><small>{{ t('deployMysqlSub') }}</small></span></label>
      <template v-if="deployForm.provider === 'mysql'">
        <label class="field">{{ t('dbHost') }}<input class="input" v-model="deployForm.host" required></label>
        <label class="field">{{ t('dbPort') }}<input class="input" type="number" v-model.number="deployForm.port" required></label>
        <label class="field">{{ t('dbName') }}<input class="input" v-model="deployForm.database" required></label>
        <label class="field">{{ t('username') }}<input class="input" v-model="deployForm.username" required autocomplete="username"></label>
        <label class="field">{{ t('password') }}<input class="input" type="password" v-model="deployForm.password" autocomplete="current-password"></label>
        <button type="button" class="btn" :disabled="deployBusy" @click="testDeploy">{{ t('testConn') }}</button>
      </template>
      <div v-if="deployError" class="form-error">{{ deployError }}</div>
      <button class="btn primary" :disabled="deployBusy">{{ deployBusy ? t('deploying') : t('startDeploy') }}</button>
    </form>
  </div>

  <div v-else-if="needsSetup || (authRequired && !user)" class="auth-wrap">
    <div class="auth-hero">
      <img class="auth-hero-logo" src="/assets/logo.svg" alt="Nexus">
      <h2>Nexus</h2>
      <p>{{ t('heroSub') }}</p>
      <ul>
        <li>{{ t('hero1') }}</li>
        <li>{{ t('hero2') }}</li>
        <li>{{ t('hero3') }}</li>
      </ul>
    </div>
    <div class="auth-card">
      <div class="brand"><img class="brand-mark" src="/assets/logo.svg" alt="Nexus">
        <span><strong>Nexus</strong><small>INFRASTRUCTURE</small></span></div>
      <h1>{{ needsSetup ? t('createAdmin') : t('login') }}</h1>
      <p>{{ needsSetup ? t('setupSub') : t('loginSub') }}</p>
      <p v-if="demoMode && !needsSetup" class="demo-hint">{{ t('demoHint') }}</p>
      <form @submit.prevent="submitAuth">
        <label class="field">{{ t('username') }}
          <input class="input" v-model="authForm.username" required autocomplete="username" :placeholder="t('usernamePh')">
        </label>
        <label class="field">{{ t('password') }}
          <input class="input" type="password" v-model="authForm.password" required minlength="8"
                 :autocomplete="authMode === 'login' ? 'current-password' : 'new-password'" :placeholder="t('passwordPh')">
        </label>
        <label class="field" v-if="needsTotp && !needsSetup">{{ t('totpCode') }}
          <input class="input" v-model="authForm.totp" inputmode="numeric" autocomplete="one-time-code"
                 maxlength="6" :placeholder="t('totpCodePh')">
        </label>
        <div v-if="authError" class="form-error">{{ authError }}</div>
        <button class="btn primary" :disabled="authBusy">{{ authBusy ? t('pleaseWait') : (needsSetup ? t('createAdminEnter') : t('loginBtn')) }}</button>
      </form>
    </div>
  </div>

  <div v-else class="shell">
    <header class="topbar">
      <div class="brand" @click="backToDashboard"><img class="brand-mark" src="/assets/logo.svg" alt="Nexus">
        <span><strong>Nexus</strong><small>INFRASTRUCTURE</small></span></div>
      <nav v-if="effectiveTheme === 'enterprise'" class="side-menu">
        <button class="side-item" :class="{active: view === 'dashboard'}" @click="backToDashboard">{{ t('overview') }}</button>
        <button class="side-item" :class="{active: view === 'detail'}" @click="backToDashboard">{{ t('servers') }}</button>
        <button class="side-item" :class="{active: view === 'monitors'}" @click="openMonitors">{{ t('navMonitors') }}</button>
        <button v-if="isAdmin" class="side-item" :class="{active: view === 'users'}" @click="openUsers">{{ t('usersAudit') }}</button>
      </nav>
      <a v-if="versionInfo && versionInfo.update_available" class="btn update-badge"
         :href="versionInfo.release_url" target="_blank" rel="noopener">⬆ {{ t('updateAvailable', {v: versionInfo.latest_version}) }}</a>
      <button class="btn" @click="refresh">↻ {{ t('refresh') }}</button>
      <button class="btn" :class="{active: view === 'monitors'}" @click="openMonitors">{{ t('navMonitors') }}</button>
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
          <div class="range-group">
            <button class="btn small" :class="{active: !groupMode}" @click="setGroupMode(false)">{{ t('flatView') }}</button>
            <button class="btn small" :class="{active: groupMode}" @click="setGroupMode(true)">{{ t('groupView') }}</button>
          </div>
          <button v-if="canWrite" class="btn" @click="bulkDialog.showModal()">{{ t('bulkAdd') }}</button>
          <button v-if="canWrite" class="btn primary" @click="openForm(null)">{{ t('addServer') }}</button>
        </div>
        <div v-if="!filtered.length" class="empty">{{ t('empty') }}</div>
        <div v-else-if="groupMode" class="group-view">
          <section v-for="g in grouped" :key="g.label" class="group-section">
            <h3 class="group-title">{{ g.label }} <span class="sub">{{ t('groupCount', { n: g.servers.length }) }}</span></h3>
            <div class="tile-grid">
              <article v-for="s in g.servers" :key="s.id" class="tile clickable" @click="openDetail(s)">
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
          </section>
        </div>
        <div v-else-if="effectiveTheme === 'bento'" class="bento-grid">
          <article v-for="s in paged" :key="s.id" class="bento-card clickable" @click="openDetail(s)" :draggable="canWrite && !groupMode" :class="{dragging: dragId === s.id, 'drag-over': dragOverId === s.id}" @dragstart="onDragStart($event, s)" @dragover="onDragOver($event, s)" @drop="onDrop($event, s)" @dragend="onDragEnd" :title="canWrite && !groupMode ? t('dragHint') : ''">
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
        <div v-else-if="effectiveTheme === 'terminal'" class="term-list">
          <div v-for="s in paged" :key="s.id" class="term-row clickable" @click="openDetail(s)" :draggable="canWrite && !groupMode" :class="{dragging: dragId === s.id, 'drag-over': dragOverId === s.id}" @dragstart="onDragStart($event, s)" @dragover="onDragOver($event, s)" @drop="onDrop($event, s)" @dragend="onDragEnd" :title="canWrite && !groupMode ? t('dragHint') : ''">
            <span>[{{ s.status === 'online' ? 'OK' : 'DOWN' }}]</span><b>{{ s.name }}</b><span>{{ s.host }}</span>
            <span>CPU {{ s.status === 'online' ? s.metrics.cpu_percent.toFixed(0) + '%' : '--' }}</span>
            <span>MEM {{ s.status === 'online' ? pct(s.metrics.memory_used_gb, s.metrics.memory_total_gb).toFixed(0) + '%' : '--' }}</span>
            <span>{{ regionLabel(s.region) }}</span>
          </div>
        </div>
        <div v-else-if="effectiveTheme === 'swiss'" class="swiss-list">
          <div v-for="(s, i) in paged" :key="s.id" class="swiss-row clickable" @click="openDetail(s)" :draggable="canWrite && !groupMode" :class="{dragging: dragId === s.id, 'drag-over': dragOverId === s.id}" @dragstart="onDragStart($event, s)" @dragover="onDragOver($event, s)" @drop="onDrop($event, s)" @dragend="onDragEnd" :title="canWrite && !groupMode ? t('dragHint') : ''">
            <span class="swiss-no">{{ String(i + 1).padStart(2, '0') }}</span>
            <div><b>{{ s.name }}</b><div class="sub">{{ s.host }} · {{ regionLabel(s.region) }}</div></div>
            <span>{{ STATUS_LABEL[s.status] }}</span>
            <span>CPU {{ s.status === 'online' ? s.metrics.cpu_percent.toFixed(1) + '%' : '—' }}</span>
            <span>{{ s.cpu_cores }} vCPU / {{ s.metrics.memory_total_gb.toFixed(0) }} GB</span>
          </div>
        </div>
        <div v-else-if="effectiveTheme === 'minimal'" class="min-list">
          <div v-for="s in paged" :key="s.id" class="min-row clickable" @click="openDetail(s)" :draggable="canWrite && !groupMode" :class="{dragging: dragId === s.id, 'drag-over': dragOverId === s.id}" @dragstart="onDragStart($event, s)" @dragover="onDragOver($event, s)" @drop="onDrop($event, s)" @dragend="onDragEnd" :title="canWrite && !groupMode ? t('dragHint') : ''">
            <span class="status" :class="s.status"><i></i></span>
            <div class="min-main"><b>{{ s.name }}</b><span class="sub">{{ regionLabel(s.region) }}</span></div>
            <span class="sub">{{ s.host }}</span>
            <b>{{ s.status === 'online' ? s.metrics.cpu_percent.toFixed(0) + '%' : t('offline') }}</b>
          </div>
        </div>
        <div v-else-if="effectiveTheme === 'glass' || effectiveTheme === 'gradient' || effectiveTheme === 'neumorph'" class="tile-grid">
          <article v-for="s in paged" :key="s.id" class="tile clickable" @click="openDetail(s)" :draggable="canWrite && !groupMode" :class="{dragging: dragId === s.id, 'drag-over': dragOverId === s.id}" @dragstart="onDragStart($event, s)" @dragover="onDragOver($event, s)" @drop="onDrop($event, s)" @dragend="onDragEnd" :title="canWrite && !groupMode ? t('dragHint') : ''">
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
            <tr v-for="s in paged" :key="s.id" class="clickable" @click="openDetail(s)" :draggable="canWrite && !groupMode" :class="{dragging: dragId === s.id, 'drag-over': dragOverId === s.id}" @dragstart="onDragStart($event, s)" @dragover="onDragOver($event, s)" @drop="onDrop($event, s)" @dragend="onDragEnd" :title="canWrite && !groupMode ? t('dragHint') : ''">
              <td><div class="server-name">{{ s.name }}</div><div class="sub">{{ s.host }}</div>
                <div class="sub expiry" v-if="s.expires_at">⏰ {{ expiryLabel(s) }}{{ s.price ? ' · ' + s.price : '' }}</div></td>
              <td><span class="status" :class="s.status"><i></i>{{ STATUS_LABEL[s.status] }}</span>
                <div class="sub" v-if="s.status === 'offline'">{{ t('dataAsOf') }} {{ fmtDate(s.metrics.collected_at) }}</div></td>
              <td class="hide-mobile">
                <template v-if="s.cpu_cores > 0"><b>{{ s.cpu_cores }} vCPU</b>
                  <div class="sub">{{ s.cpu_model || t('cpuUnknown') }}</div>
                  <div class="sub">{{ s.metrics.memory_total_gb.toFixed(1) }} GB · {{ s.metrics.disk_total_gb.toFixed(1) }} GB</div>
                </template>
                <template v-else><b>{{ t('waitingAgent') }}</b><div class="sub">{{ t('deployAgentHint') }}</div></template>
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
        <div v-if="!groupMode && pageCount > 1" style="display:flex;gap:12px;align-items:center;justify-content:flex-end;padding:12px 20px">
          <span class="sub">{{ t('pageInfo', { n: filtered.length, p: page, c: pageCount }) }}</span>
          <button class="btn small" :disabled="page <= 1" @click="page--">{{ t('prev') }}</button>
          <button class="btn small" :disabled="page >= pageCount" @click="page++">{{ t('next') }}</button>
        </div>
      </section>

      <div class="footer-note"><span>{{ t('footer') }}</span><span>{{ t('updated') }} {{ updatedAt }}</span></div>
    </template>

    <!-- monitors -->
    <template v-else-if="view === 'monitors'">
      <div class="page-head">
        <button class="btn" @click="backToDashboard">{{ t('back') }}</button>
        <div><h1>{{ t('navMonitors') }}</h1></div>
      </div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:4px">
        <span class="status" :class="monitorStats.down ? 'offline' : 'online'" style="padding:6px 12px;border:1px solid var(--border,rgba(148,163,184,.25));border-radius:999px"><i></i>{{ t('summaryMonitors', {ok: monitorStats.ok, total: monitorStats.total}) }}</span>
        <span class="status" :class="pingStats.overdue ? 'offline' : 'online'" style="padding:6px 12px;border:1px solid var(--border,rgba(148,163,184,.25));border-radius:999px"><i></i>{{ t('summaryPings', {ok: pingStats.ok, total: pingStats.total}) }}</span>
      </div>
      <section class="panel" style="margin-top:16px">
        <div class="panel-head"><h2>{{ t('monitors') }}</h2></div>
        <p class="sub" style="padding:12px 20px 0;margin:0;line-height:1.6">{{ t('monitorHelp') }}</p>
        <div v-if="!monitors.length" class="empty">{{ t('monitorEmpty') }}</div>
        <table v-else>
          <tbody>
            <tr v-for="m in monitors" :key="m.id">
              <td><span class="status" :class="m.status === 'up' ? 'online' : m.status === 'down' ? 'offline' : 'unknown'"><i></i>{{ m.status === 'up' ? t('monitorUp') : m.status === 'down' ? t('monitorDown') : t('unknown') }}</span></td>
              <td><b>{{ m.name }}</b><div class="sub">{{ m.type.toUpperCase() }} · {{ m.target }}</div></td>
              <td class="sub">{{ t('latency') }} {{ m.last_checked_at ? Math.round(m.latency_ms) + ' ms' : '—' }}
                <div v-if="m.last_error" class="sub">{{ m.last_error }}</div></td>
              <td class="sub">{{ t('uptime') }} {{ m.uptime_percent === null || m.uptime_percent === undefined ? '—' : m.uptime_percent.toFixed(1) + '%' }}</td>
              <td class="sub">{{ t('lastChecked') }} {{ m.last_checked_at ? fmtDate(m.last_checked_at) : '—' }}</td>
              <td v-if="canWrite"><button class="btn small danger" @click="removeMonitor(m)">{{ t('del') }}</button></td>
            </tr>
          </tbody>
        </table>
        <form v-if="canWrite" @submit.prevent="addMonitor" style="display:flex;gap:12px;flex-wrap:wrap;padding:16px 20px;align-items:end">
          <label class="field" style="flex:1;min-width:140px">{{ t('monitorName') }}
            <input class="input" v-model="monitorForm.name" required maxlength="100"></label>
          <label class="field">{{ t('type') || 'Type' }}
            <select class="input" v-model="monitorForm.type">
              <option value="http">HTTP</option><option value="tcp">TCP</option>
            </select></label>
          <label class="field" style="flex:2;min-width:200px">{{ t('monitorTarget') }}
            <input class="input" v-model="monitorForm.target" required
                   :placeholder="monitorForm.type === 'http' ? 'https://example.com/health' : 'example.com:443'"></label>
          <label class="field" style="width:130px">{{ t('monitorInterval') }}
            <input class="input" type="number" min="1" max="1440" v-model.number="monitorForm.interval_minutes"></label>
          <button class="btn primary">{{ t('addMonitor') }}</button>
        </form>
      </section>
      <section class="panel" style="margin-top:16px">
        <div class="panel-head"><h2>{{ t('pingChecks') }}</h2><span class="sub">{{ t('pingCheckSub') }}</span></div>
        <p class="sub" style="padding:12px 20px 0;margin:0;line-height:1.6">{{ t('pingHelp') }}</p>
        <div v-if="!pingChecks.length" class="empty">{{ t('pingEmpty') }}</div>
        <table v-else>
          <tbody>
            <tr v-for="c in pingChecks" :key="c.id">
              <td><span class="status" :class="c.status === 'ok' ? 'online' : c.status === 'overdue' ? 'offline' : 'unknown'"><i></i>{{ c.status === 'ok' ? t('pingOk') : c.status === 'overdue' ? t('pingOverdue') : t('pingWaiting') }}</span></td>
              <td><b>{{ c.name }}</b><div class="sub">{{ t('pingPeriod') }}: {{ c.period_minutes }}</div></td>
              <td class="sub">{{ t('lastPing') }} {{ c.last_ping_at ? fmtDate(c.last_ping_at) : t('neverPinged') }}</td>
              <td><button class="btn small" @click="copyPingUrl(c)">{{ t('copyPingUrl') }}</button>
                <button v-if="canWrite" class="btn small danger" @click="removePingCheck(c)">{{ t('del') }}</button></td>
            </tr>
          </tbody>
        </table>
        <form v-if="canWrite" @submit.prevent="addPingCheck" style="display:flex;gap:12px;flex-wrap:wrap;padding:16px 20px;align-items:end">
          <label class="field" style="flex:1;min-width:160px">{{ t('monitorName') }}
            <input class="input" v-model="pingForm.name" required maxlength="100"></label>
          <label class="field" style="width:150px">{{ t('pingPeriod') }}
            <input class="input" type="number" min="1" max="10080" v-model.number="pingForm.period_minutes"></label>
          <button class="btn primary">{{ t('addPingCheck') }}</button>
        </form>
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
          <button class="btn small" @click="exportHistoryCsv">{{ t('exportCsv') }}</button>
        </div>
      </div>
      <section class="detail-grid">
        <div class="chart-card"><h3>{{ t('cpuUsage') }}</h3><div class="big">{{ detail.metrics.cpu_percent.toFixed(1) }}%</div>
          <div class="sub">{{ detail.cpu_model || t('waitingAgent') }} · {{ detail.cpu_cores || '—' }} {{ t('cores') }}</div>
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
          <div class="sub">{{ detail.cpu_cores || '—' }} {{ t('cores') }} · {{ t('loadHint') }}</div>
          <div class="chart-wrap" @mousemove="chartHoverMove($event, 'load', [['load1','Load','']])" @mouseleave="chartHoverLeave"><svg viewBox="0 0 300 110" preserveAspectRatio="none">
            <line x1="0" y1="27" x2="300" y2="27" class="chart-grid"/><line x1="0" y1="55" x2="300" y2="55" class="chart-grid"/><line x1="0" y1="82" x2="300" y2="82" class="chart-grid"/>
            <polygon class="chart-area line-green" :points="chartArea('load1')"/>
            <polyline class="chart-line line-green" :points="chartPoints('load1')"/></svg><template v-if="chartHover && chartHover.id === 'load'"><div class="chart-crosshair" :style="{left: chartHover.xPct + '%'}"></div><div class="chart-tooltip" :style="{left: chartHover.xPct + '%'}"><div class="chart-tooltip-time">{{ chartHover.time }}</div><div v-for="l in chartHover.lines" :key="l.label">{{ l.label }} <b>{{ l.value }}</b></div></div></template></div>
          <div class="sub chart-stats">{{ chartStats('load1', '') }}</div></div>
        <div class="chart-card"><h3>{{ t('memoryUsed') }}</h3>
          <div class="big">{{ detail.metrics.memory_used_gb.toFixed(2) }} <small>GB</small></div>
          <div class="sub">{{ t('totalGb') }} {{ detail.metrics.memory_total_gb.toFixed(1) }} GB</div>
          <div class="chart-wrap" @mousemove="chartHoverMove($event, 'memused', [['memory_used_gb','MEM',' GB']])" @mouseleave="chartHoverLeave"><svg viewBox="0 0 300 110" preserveAspectRatio="none">
            <line x1="0" y1="27" x2="300" y2="27" class="chart-grid"/><line x1="0" y1="55" x2="300" y2="55" class="chart-grid"/><line x1="0" y1="82" x2="300" y2="82" class="chart-grid"/>
            <polygon class="chart-area line-blue" :points="chartArea('memory_used_gb')"/>
            <polyline class="chart-line line-blue" :points="chartPoints('memory_used_gb')"/></svg><template v-if="chartHover && chartHover.id === 'memused'"><div class="chart-crosshair" :style="{left: chartHover.xPct + '%'}"></div><div class="chart-tooltip" :style="{left: chartHover.xPct + '%'}"><div class="chart-tooltip-time">{{ chartHover.time }}</div><div v-for="l in chartHover.lines" :key="l.label">{{ l.label }} <b>{{ l.value }}</b></div></div></template></div>
          <div class="sub chart-stats">{{ chartStats('memory_used_gb', ' GB') }}</div></div>
        </section>
      <section class="mini-grid">
        <div class="mini-card"><span>{{ t('sysLoad') }}</span><b>{{ info('load1') }} / {{ info('load5') }} / {{ info('load15') }}</b><small>{{ t('minutes') }}</small></div>
        <div class="mini-card"><span>{{ t('processes') }}</span><b>{{ info('processes') }}</b><small>{{ t('running') }}</small></div>
        <div class="mini-card"><span>Swap</span><b>{{ info('swap_used_gb', 0) }} / {{ info('swap_total_gb', 0) }} GB</b><small>{{ t('swapLabel') }}</small></div>
        <div class="mini-card"><span>{{ t('trafficTotal') }}</span><b>↓ {{ info('network_rx_gb', 0) }} GB</b><small>↑ {{ info('network_tx_gb', 0) }} GB {{ t('sinceBoot') }}</small></div>
        <div class="mini-card"><span>{{ t('memAvailable') }}</span><b>{{ info('memory_available_gb') }} GB</b><small>{{ t('cached') }} {{ info('memory_cached_gb') }} GB</small></div>
        <div class="mini-card"><span>{{ t('agentVersion') }}</span><b>{{ detail.agent_info && detail.agent_info.hostname ? t('agentReported') : t('agentOld') }}</b><small>{{ info('hostname', t('agentUpgradeHint')) }}</small></div>
      </section>
      <section class="panel">
        <div class="panel-head"><h2>{{ t('instanceInfo') }}</h2>
          <span class="sub" v-if="trend.source === 'simulated'">{{ t('trendSimulated') }}</span>
          <span class="sub" v-else-if="trend.source === 'empty'">{{ t('trendEmpty') }}</span>
          <button v-if="canWrite" class="btn small" @click="openForm(detail)">{{ t('edit') }}</button>
          <button v-if="canWrite" class="btn small" @click="upgradeAgent(detail)">{{ t('upgradeAgent') }}</button>
          <button v-if="canWrite" class="btn small" @click="rotateToken(detail)">{{ t('resetToken') }}</button>
          <button v-if="canWrite" class="btn small danger" @click="removeServer(detail)">{{ t('del') }}</button>
        </div>
        <div class="info-list">
          <div><div class="k">{{ t('infoPublicIp') }}</div><div class="v">{{ detail.host }}</div></div>
          <div><div class="k">{{ t('infoDatacenter') }}</div><div class="v">🏢 {{ datacenterLabel(detail.region) }}</div></div>
          <div><div class="k">{{ t('infoRegion') }}</div><div class="v">{{ detail.region ? regionLabel(detail.region) : '—' }}</div></div>
          <div v-if="detail.provider"><div class="k">{{ t('provider') }}</div><div class="v">{{ detail.provider }}</div></div>
          <div><div class="k">{{ t('infoOs') }}</div><div class="v">{{ detail.operating_system || t('waitingAgent') }}</div></div>
          <div><div class="k">{{ t('infoCpuModel') }}</div><div class="v">{{ detail.cpu_model || t('waitingAgent') }}</div></div>
          <div><div class="k">{{ t('infoUptime') }}</div><div class="v">{{ detail.uptime }}</div></div>
          <div v-if="detail.tags.length"><div class="k">{{ t('infoTags') }}</div><div class="v">{{ detail.tags.join(', ') }}</div></div>
          <div v-if="detail.notes" class="notes-row"><div class="k">{{ t('infoNotes') }}</div><div class="v markdown" v-html="renderMarkdown(detail.notes)"></div></div>
          <div><div class="k">{{ t('infoCreated') }}</div><div class="v">{{ fmtDate(detail.created_at) }}</div></div>
          <div v-if="detail.expires_at"><div class="k">{{ t('infoExpires') }}</div><div class="v">{{ expiryLabel(detail) }}</div></div>
          <div v-if="detail.price"><div class="k">{{ t('price') }}</div><div class="v">{{ detail.price }}</div></div>
          <div><div class="k">{{ t('infoHostname') }}</div><div class="v">{{ info('hostname') }}</div></div>
          <div><div class="k">{{ t('infoArch') }}</div><div class="v">{{ info('arch') }}</div></div>
          <div><div class="k">{{ t('infoKernel') }}</div><div class="v">{{ info('kernel') }}</div></div>
          <div v-if="detail.agent_info && detail.agent_info.interfaces && detail.agent_info.interfaces.length"><div class="k">{{ t('infoInterfaces') }}</div><div class="v">{{ detail.agent_info.interfaces.join(', ') }}</div></div>
          <div><div class="k">Python</div><div class="v">{{ info('python') }}</div></div>
          <div><div class="k">{{ t('infoCollected') }}</div><div class="v">{{ fmtDate(detail.metrics.collected_at) }}</div></div>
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
        <div class="panel-head"><h2>{{ t('totpTitle') }}</h2></div>
        <div style="padding:18px 20px;display:flex;gap:12px;flex-wrap:wrap;align-items:center">
          <span class="sub">{{ totpEnabled ? t('totpOn') : t('totpOff') }}</span>
          <button v-if="!totpEnabled && !totpSetup" class="btn primary" @click="startTotpBind">{{ t('totpBind') }}</button>
          <button v-if="totpEnabled" class="btn danger" @click="unbindTotp">{{ t('totpUnbind') }}</button>
          <template v-if="totpSetup">
            <p class="sub" style="flex-basis:100%;margin:0">{{ t('totpSecretHint') }}</p>
            <div v-if="totpQrSvg" v-html="totpQrSvg" style="width:190px;height:190px;background:#fff;border-radius:12px;padding:6px"></div>
            <code style="flex-basis:100%;word-break:break-all">{{ totpSetup.secret }}</code>
            <code style="flex-basis:100%;word-break:break-all" class="sub">{{ totpSetup.otpauth_uri }}</code>
            <input class="input" style="width:160px" v-model="totpCode" inputmode="numeric"
                   maxlength="6" :placeholder="t('totpCodePh')">
            <button class="btn primary" @click="confirmTotpBind">{{ t('totpConfirm') }}</button>
          </template>
        </div>
      </section>
      <section class="panel" style="margin-top:16px">
        <div class="panel-head"><h2>{{ t('apiTokenTitle') }}</h2></div>
        <div style="padding:18px 20px;display:flex;gap:12px;flex-wrap:wrap;align-items:center">
          <p class="sub" style="flex-basis:100%;margin:0">{{ t('apiTokenSub') }}</p>
          <input class="input" style="flex:1;min-width:160px" v-model="apiTokenName" :placeholder="t('apiTokenName')">
          <button class="btn primary" @click="createApiToken">{{ t('apiTokenCreate') }}</button>
          <code v-if="newApiToken" style="flex-basis:100%;word-break:break-all">{{ newApiToken }}</code>
        </div>
        <table v-if="apiTokens.length">
          <thead><tr><th>{{ t('apiTokenName') }}</th><th>{{ t('registeredAt') }}</th><th>{{ t('lastUsed') }}</th><th>{{ t('actions') }}</th></tr></thead>
          <tbody>
            <tr v-for="token in apiTokens" :key="token.id">
              <td><b>{{ token.name }}</b><div class="sub">{{ token.created_by }}</div></td>
              <td class="sub">{{ fmtDate(token.created_at) }}</td>
              <td class="sub">{{ token.last_used_at ? fmtDate(token.last_used_at) : t('neverUsed') }}</td>
              <td><button class="btn danger small" @click="revokeApiToken(token)">{{ t('apiTokenRevoke') }}</button></td>
            </tr>
          </tbody>
        </table>
      </section>
      <section v-if="isAdmin" class="panel" style="margin-top:16px">
        <div class="panel-head"><h2>{{ t('alertSettingsTitle') }}</h2></div>
        <div style="padding:18px 20px">
          <p class="sub" style="margin:0 0 14px">{{ t('alertSettingsSub') }}</p>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px">
            <label class="field">{{ t('alertChannelPick') }}
              <select class="input" v-model="alertChannel">
                <option value="none">{{ t('alertChannelNone') }}</option>
                <option value="webhook">{{ t('alertChannelWebhook') + (alertChannelConfigured('webhook') ? ' · ' + t('alertConfigured') : '') }}</option>
                <option value="wecom">{{ t('alertChannelWecomRobot') + (alertChannelConfigured('wecom') ? ' · ' + t('alertConfigured') : '') }}</option>
                <option value="dingtalk">{{ t('alertChannelDingtalkRobot') + (alertChannelConfigured('dingtalk') ? ' · ' + t('alertConfigured') : '') }}</option>
                <option value="feishu">{{ t('alertChannelFeishuRobot') + (alertChannelConfigured('feishu') ? ' · ' + t('alertConfigured') : '') }}</option>
                <option value="email">{{ t('alertChannelEmailSmtp') + (alertChannelConfigured('email') ? ' · ' + t('alertConfigured') : '') }}</option>
              </select>
              <span class="sub" style="display:block;margin-top:4px">{{ t('alertChannelPickHelp') }}</span>
            </label>
            <label class="field" v-if="alertChannel === 'webhook'">{{ t('alertWebhook') }}<input class="input" v-model="alertForm.webhook_url" placeholder="https://…"><span class="sub" style="display:block;margin-top:4px">{{ t('alertWebhookHelp') }}</span></label>
            <label class="field" v-if="alertChannel === 'wecom'">{{ t('alertWecom') }}<input class="input" v-model="alertForm.wecom_url" placeholder="https://qyapi.weixin.qq.com/…"><span class="sub" style="display:block;margin-top:4px">{{ t('alertRobotHelp') }}</span></label>
            <label class="field" v-if="alertChannel === 'dingtalk'">{{ t('alertDingtalk') }}<input class="input" v-model="alertForm.dingtalk_url" placeholder="https://oapi.dingtalk.com/…"><span class="sub" style="display:block;margin-top:4px">{{ t('alertRobotHelp') }}</span></label>
            <label class="field" v-if="alertChannel === 'feishu'">{{ t('alertFeishu') }}<input class="input" v-model="alertForm.feishu_url" placeholder="https://open.feishu.cn/…"><span class="sub" style="display:block;margin-top:4px">{{ t('alertRobotHelp') }}</span></label>
            <label class="field" v-if="alertChannel === 'email'">{{ t('smtpHost') }}<input class="input" v-model="alertForm.smtp_host" placeholder="smtp.example.com"><span class="sub" style="display:block;margin-top:4px">{{ t('smtpHelp') }}</span></label>
            <label class="field" v-if="alertChannel === 'email'">{{ t('smtpPort') }}<input class="input" type="number" min="1" max="65535" v-model.number="alertForm.smtp_port"><span class="sub" style="display:block;margin-top:4px">{{ t('smtpPortHelp') }}</span></label>
            <label class="field" v-if="alertChannel === 'email'">{{ t('smtpUser') }}<input class="input" v-model="alertForm.smtp_user" autocomplete="off"><span class="sub" style="display:block;margin-top:4px">{{ t('smtpUserHelp') }}</span></label>
            <label class="field" v-if="alertChannel === 'email'">{{ t('smtpPassword') }}<input class="input" type="password" v-model="alertForm.smtp_password" autocomplete="new-password"
                   :placeholder="hasSmtpPassword ? t('smtpPasswordSetPh') : t('smtpPasswordPh')"><span class="sub" style="display:block;margin-top:4px">{{ t('smtpPasswordHelp') }}</span></label>
            <label class="field" v-if="alertChannel === 'email'">{{ t('emailTo') }}<input class="input" v-model="alertForm.email_to" placeholder="you@example.com"><span class="sub" style="display:block;margin-top:4px">{{ t('emailToHelp') }}</span></label>
            <label class="field">{{ t('cpuThreshold') }}<input class="input" type="number" min="1" max="100" v-model.number="alertForm.cpu_percent"><span class="sub" style="display:block;margin-top:4px">{{ t('cpuThresholdHelp') }}</span></label>
            <label class="field">{{ t('diskThreshold') }}<input class="input" type="number" min="1" max="100" v-model.number="alertForm.disk_percent"><span class="sub" style="display:block;margin-top:4px">{{ t('diskThresholdHelp') }}</span></label>
            <label class="field">{{ t('expiryDaysLabel') }}<input class="input" type="number" min="0" max="365" v-model.number="alertForm.expiry_days"><span class="sub" style="display:block;margin-top:4px">{{ t('expiryDaysHelp') }}</span></label>
          </div>
          <div style="display:flex;gap:12px;margin-top:16px;flex-wrap:wrap">
            <button class="btn primary" :disabled="alertBusy" @click="saveAlertSettings">{{ t('saveAlertSettings') }}</button>
            <button class="btn" :disabled="alertBusy" @click="testAlertSettings">{{ t('sendTestAlert') }}</button>
          </div>
          <div v-if="alertTestResults" style="margin-top:14px;display:flex;flex-direction:column;gap:6px">
            <div v-for="(result, channel) in alertTestResults" :key="channel" class="sub">
              <b>{{ alertChannelLabel(channel) }}</b>：
              <span :style="{ color: result.ok ? '#34d399' : '#f87171' }">{{ result.ok ? t('alertTestOk') : t('alertTestFail') }}</span>
              <span v-if="result.error">（{{ result.error }}）</span>
            </div>
            <div v-if="!Object.keys(alertTestResults).length" class="sub">{{ t('toastAlertTestNone') }}</div>
          </div>
        </div>
      </section>
      <section class="panel" style="margin-top:16px">
        <div class="panel-head"><h2>{{ t('auditLog') }}</h2>
          <span style="display:flex;gap:10px;align-items:center">
            <select class="input" style="width:auto;padding:7px 10px" :value="auditCategory"
                    @change="changeAuditCategory($event.target.value)">
              <option v-for="cat in AUDIT_CATS" :key="cat" :value="cat">
                {{ t('auditCat' + cat[0].toUpperCase() + cat.slice(1)) }}<template v-if="cat !== 'all'"> ({{ auditCategories[cat] || 0 }})</template>
              </option>
            </select>
            <button class="btn small" @click="exportBackup">{{ t('exportBackup') }}</button>
          </span>
        </div>
        <div v-if="!auditEntries.length" class="empty">{{ t('noRecords') }}</div>
        <table v-else>
          <thead><tr><th>{{ t('time') }}</th><th>{{ t('actor') }}</th><th>{{ t('action') }}</th><th>{{ t('target') }}</th></tr></thead>
          <tbody>
            <tr v-for="(entry, i) in auditEntries" :key="i">
              <td class="sub">{{ fmtDate(entry.at) }}</td>
              <td><b>{{ entry.actor }}</b></td>
              <td>{{ entry.action }}</td>
              <td class="sub">{{ entry.target }}</td>
            </tr>
          </tbody>
        </table>
        <div v-if="auditTotal" style="display:flex;gap:12px;align-items:center;justify-content:flex-end;padding:12px 20px">
          <span class="sub">{{ t('auditPageInfo', { p: auditPage, c: auditPageCount, n: auditTotal }) }}</span>
          <button class="btn small" :disabled="auditPage <= 1" @click="auditGoPage(-1)">{{ t('prev') }}</button>
          <button class="btn small" :disabled="auditPage >= auditPageCount" @click="auditGoPage(1)">{{ t('next') }}</button>
        </div>
      </section>
    </template>
  </div>

  <dialog ref="formDialog"><div class="dialog-body">
    <h2>{{ editing ? t('editServer') : t('addServerTitle') }}</h2><p class="hint" v-if="editing">{{ t('identityHint') }}</p>
    <form @submit.prevent="submitForm">
      <label class="field">{{ t('serverName') }} *<input class="input" v-model="form.name" required maxlength="100"></label>
      <label class="field">{{ t('publicIp') }} *<input class="input" v-model="form.host" required maxlength="255" :placeholder="t('publicIpPh')" :disabled="!!editing"></label>
      <template v-if="editing">
        <label class="field">{{ t('area') }}<input class="input" v-model="form.region" maxlength="100" disabled></label>
        <label class="field">{{ t('provider') }}<input class="input" v-model="form.provider" maxlength="100" disabled></label>
      </template>
      <label class="field">{{ t('tagsLabel') }}<input class="input" v-model="form.tags" placeholder="production, edge"></label>
      <div style="display:flex;gap:12px">
        <label class="field" style="flex:1">{{ t('expiresDate') }}<input class="input" type="date" v-model="form.expires_at"></label>
        <label class="field" style="flex:1">{{ t('price') }}<input class="input" v-model="form.price" maxlength="64" :placeholder="t('pricePh')"></label>
      </div>
      <label class="field">{{ t('notes') }}<textarea class="input" v-model="form.notes" maxlength="2000" rows="5" :placeholder="t('notesPh')"></textarea></label>
      <div v-if="formError" class="form-error">{{ formError }}</div>
      <div class="dialog-actions">
        <button type="button" class="btn" @click="formDialog.close()">{{ t('cancel') }}</button>
        <button class="btn primary">{{ editing ? t('saveChanges') : t('addServerTitle') }}</button>
      </div>
    </form>
  </div></dialog>

  <dialog ref="tokenDialog"><div class="dialog-body">
    <h2>{{ t('tokenTitle') }}</h2>
    <p class="sub" style="margin-bottom:12px">{{ t('tokenSub') }}</p>
    <textarea class="input command" readonly v-model="deployCommand" rows="6"></textarea>
    <div class="dialog-actions">
      <button class="btn" @click="copyDeploy">{{ t('copyCmd') }}</button>
      <button class="btn" @click="downloadDeploy">{{ t('downloadSave') }}</button>
      <button class="btn primary" @click="tokenDialog.close(); deployCommand = ''">{{ t('savedIt') }}</button>
    </div>
  </div></dialog>

  <!-- audit log is rendered inside users view via section below -->

  <dialog ref="bulkDialog"><div class="dialog-body">
    <h2>{{ t('bulkTitle') }}</h2>
    <p class="sub" style="margin-bottom:12px">{{ t('bulkSub') }}</p>
    <textarea class="input command" v-model="bulkText" rows="8"
      placeholder="tokyo-1 203.0.113.10 AkileCloud&#10;tokyo-2 203.0.113.11 AkileCloud"></textarea>
    <div class="dialog-actions">
      <button class="btn" @click="bulkDialog.close()">{{ t('cancel') }}</button>
      <button class="btn primary" :disabled="bulkBusy" @click="submitBulk">{{ bulkBusy ? t('bulkBusy') : t('bulkBtn') }}</button>
    </div>
  </div></dialog>

  <dialog ref="rotateDialog"><div class="dialog-body">
    <h2>{{ t('rotateTitle') }}</h2>
    <p class="sub" style="margin-bottom:12px">{{ t('rotateSub', { name: rotateTarget ? rotateTarget.name : '' }) }}</p>
    <form @submit.prevent="confirmRotate">
      <label class="field">{{ t('currentPassword') }}
        <input class="input" type="password" v-model="rotatePassword" required
               autocomplete="current-password" :placeholder="t('rotatePasswordPh')"></label>
      <div v-if="rotateError" class="form-error">{{ rotateError }}</div>
      <div class="dialog-actions">
        <button type="button" class="btn" @click="rotateDialog.close()">{{ t('cancel') }}</button>
        <button class="btn danger" :disabled="rotateBusy">{{ rotateBusy ? t('rotating') : t('confirmRotate') }}</button>
      </div>
    </form>
  </div></dialog>


  <div v-if="modal.open" class="modal-overlay" @click.self="closeModal(null)">
    <div class="modal-card" role="dialog" aria-modal="true">
      <h2>{{ modal.title }}</h2>
      <p v-if="modal.message" class="sub" style="margin-bottom:14px">{{ modal.message }}</p>
      <form @submit.prevent="submitModal">
        <input v-if="modal.input" class="input" :type="modal.input" v-model="modal.value"
               autocomplete="current-password" autofocus>
        <div class="dialog-actions">
          <button type="button" class="btn" @click="closeModal(null)">{{ t('cancel') }}</button>
          <button class="btn" :class="modal.danger ? 'danger' : 'primary'">{{ modal.confirmText }}</button>
        </div>
      </form>
    </div>
  </div>
  <div class="toast" :class="{show: toast}">{{ toast }}</div>
  `
});

app.mount("#app");
