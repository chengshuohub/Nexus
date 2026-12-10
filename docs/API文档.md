# Nexus API 文档

本文档描述 Nexus 服务器监控面板的 HTTP API。接口实现位于 `backend/app/main.py`，请求与响应模型位于 `backend/app/schemas.py`。面板启动后可通过 `/docs` 查看 FastAPI 自动生成的交互式文档（OpenAPI）。

## 1. 通用约定

- 基础地址：面板部署地址，例如 `https://panel.example.com`。下文路径均为相对路径。
- 数据格式：请求与响应均为 JSON（登录接口为表单，历史导出为 CSV，另有说明）。
- 时间格式：ISO 8601 字符串（UTC 或带时区偏移）。
- 错误响应：统一为 `{"detail": "错误说明"}`，HTTP 状态码见第 9 节。
- 参数校验失败返回 `422`，响应体为 FastAPI 标准校验错误结构。

## 2. 鉴权方式

面板共有四种凭据，适用范围互不重叠。

### 2.1 登录令牌（JWT）

用户登录后获得 HS256 签名的 JWT，有效期 7 天。调用受保护接口时在请求头携带：

```http
Authorization: Bearer <access_token>
```

角色分为 `viewer`（查看者，只读）、`operator`（操作员，可管理服务器与监控）、`admin`（管理员，全部权限）。权限规则由中间件统一执行：

- 未登录访问受保护接口返回 `401`。
- `viewer` 调用写接口（非 GET/HEAD）返回 `403`，例外为修改本人密码与双因素认证相关接口。
- `/api/admin/` 前缀接口仅 `admin` 可访问，其余角色返回 `403`。
- 角色变更即时生效：每次请求按令牌中的用户 ID 重新读取用户记录。

说明：登录采用 OAuth2 资源所有者密码模式（`grant_type=password`）签发 JWT，不包含授权码流程、PKCE、刷新令牌与客户端注册。

### 2.2 只读 API Token

管理员在面板中生成的长期令牌，前缀为 `nexus_api_`，服务端仅保存其 SHA-256 哈希，明文仅在生成时返回一次。使用方式与 JWT 相同（`Authorization: Bearer nexus_api_...`），但仅允许 GET/HEAD 请求，写请求返回 `403`，且不能访问 `/api/admin/` 接口。适用于外部系统只读拉取监控数据。

### 2.3 Agent Token

每台服务器一个独立令牌，创建服务器时生成并仅返回一次，服务端仅保存 SHA-256 哈希。Agent 上报心跳时在请求体 `token` 字段携带。重置令牌后旧令牌立即失效，并需要重新输入当前账号密码确认。

### 2.4 告警拉取密钥

`GET /api/alerts/pending` 使用共享密钥鉴权：请求头 `x-alert-key` 必须与环境变量 `VPS_PANEL_ALERT_PULL_KEY` 一致（常量时间比较）。未设置该环境变量时接口始终返回 `401`。该接口供外部中继程序拉取排队的告警文本，拉取后队列清空。

### 2.5 公开接口

以下接口无需登录：`/health`、`/api/auth/status`、`/api/auth/register`（仅无管理员时可用）、`/api/auth/token`、`/api/agents/heartbeat`（Agent Token 鉴权）、`/api/alerts/pending`（拉取密钥鉴权）、`/api/setup/status`、`/api/setup/test`、`/api/setup/deploy`（部署完成后关闭）、`/api/ping/{token}`（路径中的令牌即凭据）。

## 3. 认证接口

### 3.1 查询认证状态

`GET /api/auth/status`，公开。

响应示例：

```json
{
  "auth_required": true,
  "demo": false,
  "needs_setup": false,
  "needs_deploy": false,
  "authenticated": true,
  "user": {"id": 1, "username": "admin", "role": "admin", "is_admin": true, "created_at": "2026-12-11T00:00:00", "totp_enabled": false}
}
```

`needs_setup` 为真表示尚无管理员，前端应引导创建首个管理员；`needs_deploy` 为真表示尚未完成部署向导。

### 3.2 创建首个管理员（注册）

`POST /api/auth/register`，公开，成功返回 `201`。

请求体：

```json
{"username": "admin", "password": "至少8位密码"}
```

用户名规则：3–64 位字母、数字、`_`、`.`、`-`。已有管理员时注册关闭，返回 `403`；用户名重复返回 `409`；同一来源 IP 5 分钟内最多 10 次尝试，超限返回 `429`。首个注册用户自动成为管理员。响应为用户对象（同 3.1 中 `user`）。

### 3.3 登录

`POST /api/auth/token`，公开，表单编码（`application/x-www-form-urlencoded`）。

| 参数 | 必填 | 说明 |
|---|---|---|
| `username` | 是 | 用户名 |
| `password` | 是 | 密码 |
| `grant_type` | 否 | 固定 `password`，其他值返回 `400` |
| `totp` | 条件必填 | 已绑定双因素认证时必填 6 位动态码 |

响应示例：

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 604800,
  "user": {"id": 1, "username": "admin", "role": "admin", "is_admin": true, "created_at": "2026-12-11T00:00:00", "totp_enabled": true}
}
```

错误：用户名或密码错误返回 `401`（`Incorrect username or password`）；已绑定双因素但未提供动态码返回 `401`（`totp code required`），动态码错误返回 `401`（`totp code incorrect`）。登录失败计入限流：同一来源 IP 5 分钟内失败 10 次后返回 `429`；未提供动态码的提示性失败不计入限流。

### 3.4 当前用户

`GET /api/auth/me`，需登录。响应为用户对象；未登录返回 `401`。

### 3.5 修改本人密码

`PUT /api/auth/password`，需登录（含 `viewer`）。

请求体：`{"current_password": "当前密码", "new_password": "新密码"}`，新密码至少 8 位。当前密码错误返回 `401`。成功响应 `{"ok": true}`。

### 3.6 双因素认证（TOTP）

| 接口 | 方法与路径 | 权限 | 说明 |
|---|---|---|---|
| 查询状态 | `GET /api/auth/totp` | 登录用户 | 返回 `{"enabled": true/false}` |
| 开始绑定 | `POST /api/auth/totp/setup` | 登录用户 | 生成待确认密钥，返回 `{"secret": "...", "otpauth_uri": "otpauth://..."}`；已绑定返回 `409` |
| 确认绑定 | `POST /api/auth/totp/enable` | 登录用户 | 请求体 `{"code": "6位动态码"}`；无待确认密钥返回 `400`，动态码错误返回 `401` |
| 解绑 | `DELETE /api/auth/totp` | 登录用户 | 请求体 `{"password": "当前密码"}`；密码错误返回 `401` |

只读 API Token 不能调用双因素接口。动态码为 RFC 6238 TOTP（SHA-1、6 位、30 秒周期），验证时接受前后各一个周期以容忍时钟偏差。

## 4. 服务器接口

### 4.1 总览汇总

`GET /api/dashboard/summary`，需登录。

```json
{"total_servers": 4, "online_servers": 2, "offline_servers": 2, "average_cpu_percent": 34.0}
```

### 4.2 总览趋势

`GET /api/dashboard/trend?range=24h`，需登录。返回全部服务器聚合的历史趋势点数组。

### 4.3 服务器列表

`GET /api/servers`，需登录。返回服务器对象数组，按保存的展示顺序排序。服务器对象结构：

```json
{
  "id": "vps-0123456789ab",
  "name": "示例服务器",
  "host": "203.0.113.10",
  "region": "示例地区",
  "provider": "示例服务商",
  "operating_system": "Debian 13",
  "cpu_model": "示例 CPU",
  "cpu_cores": 2,
  "created_at": "2026-12-11T00:00:00",
  "updated_at": "2026-12-11T00:00:00",
  "notes": "",
  "status": "online",
  "uptime": "3 days",
  "tags": ["生产"],
  "metrics": {
    "cpu_percent": 12.0, "memory_used_gb": 0.8, "memory_total_gb": 2.0,
    "disk_used_gb": 10.0, "disk_total_gb": 40.0,
    "network_upload_mb_s": 0.1, "network_download_mb_s": 0.2,
    "collected_at": "2026-12-11T00:00:00", "load1": 0.3
  },
  "agent_info": {},
  "expires_at": "2027-12-31",
  "price": "",
  "monthly_quota_gb": 0
}
```

`status` 取值 `online` / `offline` / `unknown`；超过离线判定时间（默认 180 秒）无心跳判定为 `offline`。`agent_info` 为 Agent 上报的扩展信息（主机名、内核、负载、进程数、Swap、累计流量、网卡等），未上报时为空对象。

### 4.4 创建服务器

`POST /api/servers`，`operator` 及以上，成功返回 `201`。

请求体字段（`name`、`host` 必填，其余可选）：

| 字段 | 类型 | 约束 |
|---|---|---|
| `name` | string | 1–100 字符，非空白 |
| `host` | string | 合法 IP 地址 |
| `region` / `provider` | string | 最长 100 字符 |
| `operating_system` / `cpu_model` | string | 最长 160 字符 |
| `cpu_cores` | int | 1–1024，默认 1 |
| `memory_total_gb` / `disk_total_gb` | float | 大于 0，默认 1 |
| `notes` | string | 最长 2000 字符，支持 Markdown 渲染 |
| `tags` | string 数组 | 最多 20 个 |
| `expires_at` | string | `YYYY-MM-DD` |
| `price` | string | 最长 64 字符 |
| `monthly_quota_gb` | float | 月流量配额，0 表示不限 |

未知字段返回 `422`。名称或 IP 与已有服务器重复返回 `409`；IP 格式错误返回 `400`。响应为服务器对象并附加 `agent_token` 字段（仅本次返回）。

### 4.5 服务器详情

`GET /api/servers/{server_id}`，需登录。不存在返回 `404`。

### 4.6 更新服务器

`PUT /api/servers/{server_id}`，`operator` 及以上。请求体同创建。名称或 IP 重复返回 `409`，不存在返回 `404`。注：面板界面中 IP、地区、服务商在编辑时锁定，接口层仍接受完整字段。

### 4.7 删除服务器

`DELETE /api/servers/{server_id}`，`operator` 及以上。成功返回 `{"id": "...", "deleted": true}`，不存在返回 `404`。删除同时移除其 Agent Token。

### 4.8 保存展示顺序

`PUT /api/servers/order`，`operator` 及以上。请求体 `{"ids": ["id1", "id2"]}`，未知或重复 ID 被过滤。响应 `{"ok": true, "ids": [...]}`。

### 4.9 最新指标

`GET /api/servers/{server_id}/metrics/latest`，需登录。返回 `metrics` 对象结构（见 4.3）。不存在返回 `404`。

### 4.10 历史指标

`GET /api/servers/{server_id}/metrics/history?range=1h`，需登录。`range` 取值 `1h` / `6h` / `24h` / `7d`，默认 `1h`，非法值返回 `422`。

```json
{
  "server_id": "vps-0123456789ab",
  "range": "1h",
  "source": "agent",
  "points": [
    {"timestamp": "2026-12-11T00:00:00", "cpu_percent": 12.0, "memory_percent": 40.0,
     "disk_percent": 25.0, "network_upload_mb_s": 0.1, "network_download_mb_s": 0.2,
     "memory_used_gb": 0.8, "load1": 0.3}
  ]
}
```

`source` 取值：`agent`（真实采样）、`simulated`（演示种子数据）、`empty`（尚无采样）。数据按时间桶降采样返回平均值。

### 4.11 历史导出 CSV

`GET /api/servers/{server_id}/history.csv?range=24h`，需登录。返回 `text/csv` 附件，列为 `timestamp,cpu_percent,memory_percent,disk_percent,memory_used_gb,network_download_mb_s,network_upload_mb_s,load1`。

### 4.12 月度流量

`GET /api/servers/{server_id}/traffic/monthly`，需登录。返回数组 `[{"month": "2026-12", "download_gb": 10.5, "upload_gb": 3.2}]`。

## 5. Agent 接口

### 5.1 重置 Agent Token

`POST /api/servers/{server_id}/agent-token`，`operator` 及以上。请求体 `{"password": "当前账号密码"}`，密码错误返回 `401`，服务器不存在返回 `404`。

```json
{"server_id": "vps-0123456789ab", "token": "<新令牌>", "message": "Token shown once; the previous token no longer works."}
```

重置后旧令牌立即失效，服务器随即按离线处理，直至 Agent 使用新令牌上报。

### 5.2 撤销 Agent Token

`DELETE /api/servers/{server_id}/agent-token`，`operator` 及以上。成功返回 `{"id": "...", "revoked": true}`。

### 5.3 请求 Agent 升级

`POST /api/servers/{server_id}/agent-upgrade`，`operator` 及以上。标记强制升级，Agent 在下一次心跳响应中收到 `force_update: true` 后重新下载自身。成功返回 `{"id": "...", "upgrade_queued": true}`。

### 5.4 Agent 心跳上报

`POST /api/agents/heartbeat`，Agent Token 鉴权（请求体内）。

请求体字段：`server_id`、`token`、`cpu_percent`（0–100）、`memory_used_gb`、`memory_total_gb`、`disk_used_gb`、`disk_total_gb`、`network_upload_mb_s`、`network_download_mb_s`、`operating_system`、`cpu_model`、`cpu_cores`，可选 `agent_version`、`uptime`、`info`（扩展信息对象）。已用内存/磁盘不得超过总量，否则返回 `422`。

响应：

```json
{"server_id": "vps-0123456789ab", "accepted": true, "collected_at": "2026-12-11T00:00:00", "agent_latest_version": "0.3.0", "force_update": false}
```

令牌无效或服务器不存在返回 `401`。限流：同一来源 IP 与服务器组合每分钟最多 240 次，超限返回 `429`。

### 5.5 下载 Agent 脚本

`GET /agent/vps_agent.py`，公开。返回 Agent Python 脚本，供一行命令部署使用。

## 6. 监控接口

### 6.1 服务探活

| 接口 | 方法与路径 | 权限 | 说明 |
|---|---|---|---|
| 列表 | `GET /api/monitors` | 登录 | 返回探活对象数组 |
| 创建 | `POST /api/monitors` | operator 及以上 | 成功返回 `201` |
| 删除 | `DELETE /api/monitors/{monitor_id}` | operator 及以上 | 不存在返回 `404` |

创建请求体：`{"name": "名称", "type": "http", "target": "https://example.com/health", "interval_minutes": 5}`。`type` 为 `http` 时 `target` 必须为 `http://` 或 `https://` 开头的 URL；为 `tcp` 时必须为 `host:port` 形式，格式错误返回 `400`。`interval_minutes` 范围 1–1440。

探活对象包含 `status`（`up` / `down` / `unknown`）、`latency_ms`、`last_checked_at`、`last_error`、`uptime_percent`（最近 100 次检查的可用率，无记录为 `null`）。

### 6.2 心跳监测

| 接口 | 方法与路径 | 权限 | 说明 |
|---|---|---|---|
| 列表 | `GET /api/checks` | 登录 | 返回监测对象数组（含 `ping_path`） |
| 创建 | `POST /api/checks` | operator 及以上 | 成功返回 `201` |
| 删除 | `DELETE /api/checks/{check_id}` | operator 及以上 | 不存在返回 `404` |

创建请求体：`{"name": "名称", "period_minutes": 60}`，周期范围 1–10080 分钟。监测对象 `status` 取值 `ok` / `overdue` / `waiting`。

### 6.3 心跳上报（Ping）

`GET /api/ping/{token}`，公开，路径令牌即凭据。定时任务在执行末尾请求该地址报平安。成功返回 `{"ok": true, "name": "名称", "last_ping_at": "..."}`；令牌未知返回 `404`；同一来源 IP 每分钟限流 240 次，超限返回 `429`。

## 7. 管理接口（admin）

以下接口均位于 `/api/admin/` 前缀，仅 `admin` 角色可访问。

### 7.1 用户管理

| 接口 | 方法与路径 | 说明 |
|---|---|---|
| 用户列表 | `GET /api/admin/users` | 返回用户对象数组 |
| 创建用户 | `POST /api/admin/users` | 请求体同注册；新用户默认为 `viewer`；重复返回 `409` |
| 删除用户 | `DELETE /api/admin/users/{user_id}` | 不能删除本人或最后一名管理员（`400`）；不存在返回 `404` |
| 分配角色 | `PUT /api/admin/users/{user_id}/role` | 请求体 `{"role": "viewer/operator/admin"}`；不能降级本人（`400`） |
| 重置密码 | `PUT /api/admin/users/{user_id}/password` | 请求体 `{"new_password": "新密码"}`；不存在返回 `404` |

### 7.2 只读 API Token 管理

| 接口 | 方法与路径 | 说明 |
|---|---|---|
| 生成 | `POST /api/admin/api-tokens` | 请求体 `{"name": "名称"}`；响应含明文 `token`，仅返回一次 |
| 列表 | `GET /api/admin/api-tokens` | 返回令牌元数据（不含明文与哈希） |
| 撤销 | `DELETE /api/admin/api-tokens/{token_id}` | 不存在返回 `404` |

### 7.3 告警设置

| 接口 | 方法与路径 | 说明 |
|---|---|---|
| 读取 | `GET /api/admin/alert-settings` | 返回生效配置；SMTP 密码仅以 `has_smtp_password` 布尔表示 |
| 保存 | `PUT /api/admin/alert-settings` | 部分更新；省略字段保持不变，`smtp_password` 为空表示不修改 |
| 发送测试 | `POST /api/admin/alert-settings/test` | 向所有已配置渠道发送测试消息，返回逐渠道结果 |
| 队列测试 | `POST /api/admin/alerts/test` | 向告警拉取队列写入一条测试文本 |

告警设置字段：`webhook_url`、`wecom_url`、`dingtalk_url`、`feishu_url`、`smtp_host`、`smtp_port`、`smtp_user`、`smtp_password`、`email_to`、`cpu_percent`、`disk_percent`、`expiry_days`。面板中保存的值优先于环境变量；显式清空某字段将覆盖环境变量（即停用该渠道）。

发送测试响应示例：

```json
{"results": {"feishu": {"ok": true, "error": ""}, "email": {"ok": false, "error": "连接失败说明"}}}
```

未配置的渠道不出现在结果中。

### 7.4 审计日志

`GET /api/admin/audit?page=1&page_size=20&category=login`

| 参数 | 说明 |
|---|---|
| `page` | 页码，默认 1 |
| `page_size` | 每页条数，默认 20，上限 100 |
| `category` | 可选分类：`login` / `server` / `user` / `security` / `monitor` / `other`，`all` 或省略表示全部；未知分类返回 `400` |

```json
{
  "items": [{"at": "2026-12-11T00:00:00+00:00", "actor": "admin", "action": "登录成功", "target": "203.0.113.1", "category": "login"}],
  "total": 1, "page": 1, "page_size": 20,
  "categories": {"login": 1, "server": 0, "user": 0, "security": 0, "monitor": 0, "other": 0}
}
```

`categories` 计数覆盖全量日志，不受当前筛选影响。审计日志保留最近 500 条。

### 7.5 备份导出

`GET /api/admin/backup`。返回 `{"exported_at": "...", "servers": [...], "users": [...], "audit": [...]}`。用户数据不含密码哈希；该导出为配置快照，不含历史指标与令牌，不能替代数据库备份（见《部署运维》）。

## 8. 系统接口

### 8.1 健康检查

`GET /health`，公开。数据库可达返回 `{"status": "ok"}`，不可达返回 `503`。

### 8.2 版本信息

`GET /api/version`，需登录。返回当前版本与缓存的最新版本检查结果：

```json
{"version": "1.0.0", "latest_version": "1.0.0", "update_available": false, "release_url": ""}
```

后台每日检查一次 GitHub Release（失败静默），可通过环境变量关闭。

### 8.3 部署向导

| 接口 | 方法与路径 | 说明 |
|---|---|---|
| 状态 | `GET /api/setup/status` | 返回 `{"needs_deploy": true/false}` |
| 测试连接 | `POST /api/setup/test` | 请求体含 `provider` 及 MySQL 连接字段；失败返回 `400` |
| 执行部署 | `POST /api/setup/deploy` | 选择 `sqlite` 或 `mysql`；MySQL 自动建表并热切换；迁移失败返回 `500` |

部署完成或已通过环境变量配置数据库后，向导接口关闭，`test` 与 `deploy` 返回 `403`。

### 8.4 告警拉取

`GET /api/alerts/pending`，拉取密钥鉴权（见 2.4）。返回排队告警数组（元素为 `{"at": "时间", "text": "告警文本"}`，队列最多保留 100 条），拉取后队列清空。密钥不匹配返回 `401`。

## 9. 错误码一览

| 状态码 | 含义 | 典型场景 |
|---|---|---|
| 400 | 请求不合法 | 目标格式错误、删除本人、未知审计分类、`grant_type` 不支持 |
| 401 | 未认证或凭据错误 | 未登录、密码错误、动态码缺失或错误、Agent Token 无效、拉取密钥错误 |
| 403 | 权限不足 | 注册已关闭、查看者写操作、非管理员访问管理接口、只读 Token 写操作、向导已关闭 |
| 404 | 资源不存在 | 服务器、用户、探活、心跳监测、API Token、Ping 令牌不存在 |
| 409 | 资源冲突 | 用户名重复、服务器名称或 IP 重复、双因素已绑定 |
| 422 | 参数校验失败 | 字段缺失、类型错误、超出取值范围、未知字段 |
| 429 | 请求过于频繁 | 登录失败限流、注册限流、心跳与 Ping 限流 |
| 500 | 服务器内部错误 | 部署向导数据库迁移失败 |
| 503 | 服务不可用 | 健康检查时数据库不可达、相关服务未启用 |
