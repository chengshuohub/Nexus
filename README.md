# Nexus

> 服务器监控面板 —— 八套主题、OAuth2 账号、Agent 心跳、告警与流量统计。

VPS 监控管理面板：Agent 心跳上报真实指标，浏览器里管理全部服务器。后端 Python + FastAPI，前端 Vue 3（本地 vendored，无构建步骤）。Agent 不使用 SSH，不保存密码或私钥。

## 功能一览

- **监控**：CPU/内存/磁盘/网络/负载/进程/Swap/累计流量，详情页多图表 + 每月流量统计，离线自动判定
- **账号权限**：OAuth2 登录、数据库用户、管理员/操作员/查看者三级角色，注册关闭、管理员建号
- **首次部署向导**：浏览器里选 SQLite 临时库或 MySQL，测试连接、自动建表、热切换
- **八套独立主题**：深色玻璃、浅色极简、终端黑客、Bento 卡片、企业后台、拟态柔和、渐变活力、瑞士蓝图，切换即时生效
- **告警**：离线、CPU/磁盘超阈值、到期提醒，Webhook 推送
- **管理**：批量添加、一行部署命令、到期/价格、服务商与标签筛选、分页、审计日志、备份导出
- **Agent**：一行命令部署、自动更新、Token 轮换需密码确认，支持 Linux 与 macOS

## 文档

- [使用文档](docs/使用文档.md)：快速开始、部署向导、Agent 部署、监控与告警、常见问题
- [设计文档](docs/设计文档.md)：需求、关键设计决策与取舍、数据模型、安全设计
- [架构图](docs/架构图.md)：系统架构、时序图、告警流程、组件与目录结构
- [API 文档](docs/API文档.md)：全部接口、鉴权方式、参数与错误码
- [部署运维](docs/部署运维.md)：部署方式、环境变量、备份恢复、升级与故障排查
- [安全说明](docs/安全说明.md)：威胁模型、已实现防护、部署安全清单与已知边界
- [参与贡献](CONTRIBUTING.md)：开发环境、测试、代码规范与 PR 流程
- [更新日志](CHANGELOG.md)：版本变更记录

## 主题效果图

| 深色玻璃 | 浅色极简 | 终端黑客 | Bento 卡片 |
|---|---|---|---|
| ![深色玻璃](docs/screenshots/glass.jpg) | ![浅色极简](docs/screenshots/minimal.jpg) | ![终端黑客](docs/screenshots/terminal.jpg) | ![Bento](docs/screenshots/bento.jpg) |
| 企业后台 | 拟态柔和 | 渐变活力 | 瑞士蓝图 |
| ![企业后台](docs/screenshots/enterprise.jpg) | ![拟态柔和](docs/screenshots/neumorph.jpg) | ![渐变活力](docs/screenshots/gradient.jpg) | ![瑞士蓝图](docs/screenshots/swiss.jpg) |

## 一键安装（非 Docker）

```bash
curl -fsSL https://raw.githubusercontent.com/chengshuohub/Nexus/main/install.sh | bash
```

脚本会检测 Python 3.10+，克隆到 `~/nexus`，建 venv 装依赖并后台启动，打印访问地址。常用选项：`NEXUS_DIR=~/nexus NEXUS_PORT=8000`；加 `NEXUS_SYSTEMD=1`（Linux）则生成并启用 systemd 服务 `nexus`。重复执行即更新并重启。

## Docker 一键部署（推荐）

```bash
git clone https://github.com/chengshuohub/Nexus.git
cd Nexus
docker compose up -d
```

打开 <http://127.0.0.1:8000>，首次访问进入部署向导选数据库，数据持久化在 `./data/`。

## 手动部署

```bash
git clone https://github.com/chengshuohub/Nexus.git
cd Nexus
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

## 首次部署向导

全新部署打开浏览器会自动进入向导：选择 **SQLite 临时数据库**（单文件、开箱即用）或 **MySQL**（填主机/端口/库名/账号/密码，可测试连接），点「开始部署」后自动建表并热切换，无需重启；接着创建管理员账号。部署完成后向导锁死。已有环境变量配置的部署不会出现向导。

---
## 功能

- 仪表盘统计服务器总数、在线数、离线数及平均 CPU 使用率。
- 服务器列表和详情 API，展示运行状态、CPU、内存和磁盘用量。
- 独立服务器详情页，显示实例配置、网络速率和模拟历史趋势。
- 服务器配置的添加、编辑、删除、搜索、筛选及分页管理。
- SQLite 持久化服务器信息。默认不导入演示服务器；仅当设置 `VPS_PANEL_SEED_DEMO=1` 时，首次初始化才导入模拟服务器（趋势接口会以 `source: simulated` 标识）。
- Vue 3 单页应用：深色/浅色主题、服务器列表与详情、趋势图、用户管理。
- SQLite 与 SQLAlchemy 数据提供器共享服务器、应用元数据和监控历史访问接口。
- 默认使用 SQLite；MySQL Provider 可显式选择，但不会自动建表或运行 Alembic 迁移。
- VPS Agent 可通过一次性 Token 上报真实硬件信息、心跳和资源指标；Agent 上报后，详情页显示真实 CPU、内存、磁盘、系统和在线状态。
- 地区、服务商、操作系统、CPU 型号及容量字段属于探测数据，在管理表单中只读，不能手动覆盖；Agent 未上报时显示“等待 Agent 上报”。

## 环境

- Python 3.9.6 或更高版本。
- 依赖列于 `requirements.txt`。本项目不会自动安装依赖。

## 启动

在项目根目录运行（不会自动安装依赖）：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

然后打开 <http://127.0.0.1:8000>。交互式 API 文档位于 <http://127.0.0.1:8000/docs>。

### 面板登录与用户权限（OAuth2.0）

面板使用 OAuth2.0 密码模式登录，用户数据保存在数据库 `users` 表（密码 PBKDF2 哈希存储），登录后签发 JWT 访问令牌。

- **管理员种子账号**：启动时若设置了 `VPS_PANEL_ADMIN_PASSWORD`（或旧的 `VPS_PANEL_PASSWORD`），会自动创建管理员账号（用户名由 `VPS_PANEL_ADMIN_USERNAME` 指定，默认 `admin`）。公网部署务必设置。
- **注册**：无管理员时首次访问创建管理员；之后注册关闭，账号只能由管理员创建（默认查看权限）。
- **角色**：`viewer` 查看者（只读）、`operator` 操作员（可增删改服务器、重置 Agent Token）、`admin` 管理员（全部权限 + 在「用户管理」页为用户分配角色）。
- 全新安装且未设置管理员环境变量时，第一个注册的用户成为管理员，避免无人能分配权限；已有用户后注册一律为查看者。
- Agent 心跳接口不受面板登录影响，仍用各自的 Token 鉴权。

接口：`POST /api/auth/register` 注册、`POST /api/auth/token`（表单 `username`/`password`/`grant_type=password`）登录换令牌、`GET /api/auth/me` 当前用户、`GET /api/admin/users` 与 `PUT /api/admin/users/{id}/role` 管理员分配权限。

开发调试可追加 `--reload`。公网部署时请使用反向代理或 Tailscale，不要把开发服务器直接暴露到互联网。

从总览点击服务器进入详情页，也可以直接访问 `http://127.0.0.1:8000/servers/{server_id}`，例如 `/servers/vps-sg-01`。详情页使用确定性生成的模拟历史监控数据，不连接真实服务器。

应用启动时会在项目目录下创建 `data/servers.sqlite3`。已有服务器记录会保留；演示数据仅在 `VPS_PANEL_SEED_DEMO=1` 且首次初始化、服务器表为空时导入。项目使用 Python 内置 `sqlite3`，无需额外数据库依赖。

如环境中尚未安装依赖，请先按环境管理流程安装 `requirements.txt` 中的依赖；本项目不会自行安装软件。

通过 `VPS_PANEL_DB_PROVIDER` 选择持久化 Provider；默认值为 `sqlite`，因此未设置变量时 FastAPI 继续使用项目内的 SQLite 数据库。仅在明确准备使用 MySQL 时设置为 `mysql`。MySQL 连接参数来自 `VPS_PANEL_DB_USER`、`VPS_PANEL_DB_PASSWORD`，以及可选的 `VPS_PANEL_DB_HOST`、`VPS_PANEL_DB_PORT`、`VPS_PANEL_DB_NAME`。不要将密码写入源码、配置文件或日志。MySQL Provider 不会自动创建表、写入演示服务器或执行 Alembic；请单独评估和运行迁移。本项目不在 Provider 初始化时迁移 SQLite 数据。

SQLite 的旧服务器记录会通过增量初始化补齐排序字段和监控历史表，不重建或覆盖服务器表。服务器列表保留插入顺序。历史 API 优先读取所选范围内已持久化的采样；没有持久化采样时，仍返回带模拟数据语义的确定性演示趋势。

### Alembic 迁移

迁移基础设施使用 Alembic 管理 ORM schema 版本。运行迁移前，必须通过本机安全的环境注入方式设置 `VPS_PANEL_MIGRATION_DATABASE_URL`；项目不提供默认目标，也不会把凭据保存在配置文件中。未设置 URL 时命令立即失败。迁移入口拒绝 `it_delivery_practice`，并在 Alembic 创建版本表之前拒绝未受 Alembic 管理的非空数据库。

在已明确核对目标环境后，升级命令为 `alembic upgrade head`。本项目的 downgrade 限定为 pytest 临时 SQLite 数据库，通过测试配置授权；不要对 MySQL 执行 downgrade。此迁移只建立结构，不迁移 SQLite 业务数据。FastAPI 仍使用 SQLite Provider。

## API

- `GET /api/dashboard/summary`：仪表盘摘要。
- `GET /api/servers`：服务器列表。
- `POST /api/servers`：创建服务器。
- `GET /api/servers/{server_id}`：单台服务器详情。
- `PUT /api/servers/{server_id}`：更新服务器配置。
- `DELETE /api/servers/{server_id}`：删除指定服务器。
- `GET /api/servers/{server_id}/metrics/latest`：最新资源用量。
- `GET /api/servers/{server_id}/metrics/history?range=1h`：获取带升序时间戳的历史指标；`range` 支持 `1h`、`6h`、`24h`、`7d`。
- `GET /health`：应用健康状态。

网络上传和下载速率分别以 MB/s 返回和显示。

### VPS Agent

为已创建服务器生成一次性 Agent Token：

```bash
curl -X POST http://127.0.0.1:8000/api/servers/<server_id>/agent-token
```

Token 只在响应中显示一次，服务端只保存哈希；重新生成会使旧 Token 立即失效，也可 `DELETE /api/servers/<server_id>/agent-token` 撤销。不要将 Token 写入 Git 或日志。在 Linux VPS 上复制 `agent/vps_agent.py`，设置以下环境变量后运行：

```bash
export VPS_PANEL_URL=https://your-panel.example.com
export VPS_AGENT_SERVER_ID=<server_id>
export VPS_AGENT_TOKEN=<one-time-token>
python3 agent/vps_agent.py
```

Agent 通过 `/api/agents/heartbeat` 上报操作系统、CPU、内存、磁盘和网络指标；Token 无效时请求会被拒绝。当前 Agent 使用 Linux `/proc` 和磁盘 API，不保存 SSH 密码或私钥。

#### 在远程 Linux VPS 上运行

先在面板中创建服务器并复制公网 IP，然后在面板 API 生成一次性 Token。Token 只显示一次，泄露后应重新生成。远程 VPS 上执行：

```bash
git clone https://github.com/chengshuohub/Nexus.git
cd Nexus
export VPS_PANEL_URL=http://<面板的可访问地址>:8000
export VPS_AGENT_SERVER_ID=<服务器 ID>
export VPS_AGENT_TOKEN=<一次性 Token>
python3 agent/vps_agent.py
```

确认面板可访问后，详情页刷新即可看到真实数据。Agent 进程需要持续运行；生产环境建议使用 systemd、Docker 或进程管理器托管，并通过环境文件注入 Token，禁止将 Token 提交到 Git。

#### systemd 面板服务示例

```ini
[Service]
WorkingDirectory=/opt/vps-panel
EnvironmentFile=/opt/vps-panel/.env
# .env 中务必包含 VPS_PANEL_PASSWORD=<强密码>，否则面板无登录保护
ExecStart=/opt/vps-panel/.venv/bin/uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
Restart=always
```

服务更新后执行：

```bash
git pull origin main
sudo systemctl daemon-reload
sudo systemctl restart vps-panel
sudo journalctl -u vps-panel -n 100 --no-pager
```

不要在 README、`.env`、日志或截图中公开数据库密码和 Agent Token。

## 测试

在项目根目录运行：

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

测试通过 FastAPI 的测试客户端检查仪表盘、详情、历史范围与稳定性，以及服务器创建、重复检查、更新、删除和 SQLite 重启持久化。数据库测试使用 pytest 临时目录。

Alembic 测试同样使用 pytest 临时 SQLite 数据库，覆盖升级、降级、重复升级、版本记录、结构差异、唯一约束、索引、排序字段和级联删除。MySQL DDL 通过 dialect 静态编译检查；Provider 一致性测试在临时 SQLite 上运行。

### MySQL 集成测试

常规测试只发现 `backend/tests`，不会连接 MySQL。真实 MySQL 迁移测试位于独立目录，必须显式运行，并通过本机安全环境注入设置 `VPS_PANEL_MYSQL_TEST_ADMIN_URL`。该管理连接必须使用 `mysql+pymysql`、`127.0.0.1:3306`、完整认证信息且不指定数据库；测试程序会创建并只删除本次运行生成、带固定前缀的随机临时数据库。未配置该变量时，集成测试会跳过。

```bash
python -m pytest backend/integration_tests/test_mysql_migrations.py -v
```

测试中的故障注入使用独立临时数据库，用于确认 MySQL DDL 部分提交后必须停止重试并保留现场。不要对正式数据库设置该测试变量。


## 运行行为说明

- **离线判定**：Agent 超过 `VPS_PANEL_OFFLINE_AFTER_SECONDS`（默认 180 秒）未上报，服务器自动显示为离线。
- **历史数据**：心跳采样保留 `VPS_PANEL_HISTORY_RETENTION_DAYS`（默认 30 天），超期自动清理；趋势接口按时间桶降采样返回平均值。
- **地区/服务商探测**：地区或服务商为空时，后台异步通过 ipwho.is 查询公网 IP 归属（每天最多一次，不阻塞心跳）；设置 `VPS_PANEL_GEOIP=0` 可关闭，避免把服务器 IP 发给第三方。
- **并发**：心跳与编辑在进程内串行化，请以单 worker 运行 uvicorn。

## 告警

服务器离线、CPU/磁盘超阈值（`VPS_PANEL_ALERT_CPU_PERCENT` /
`VPS_PANEL_ALERT_DISK_PERCENT`，默认 90）、到期前提醒
（`VPS_PANEL_ALERT_EXPIRY_DAYS`，默认 7 天）会触发告警，可同时配置多个渠道并行发送，失败只记日志：

| 渠道 | 环境变量 | 说明 |
|---|---|---|
| 通用 Webhook | `VPS_PANEL_ALERT_WEBHOOK_URL` | POST JSON `{"text": "..."}`，可接 Telegram 中转/Slack |
| 企业微信 | `VPS_PANEL_ALERT_WECOM_URL` | 群机器人 Webhook 地址 |
| 钉钉 | `VPS_PANEL_ALERT_DINGTALK_URL` | 群机器人 Webhook 地址（建议开启关键词/加签并在 URL 带签名） |
| 飞书 | `VPS_PANEL_ALERT_FEISHU_URL` | 群机器人 Webhook 地址 |
| 邮件 | `VPS_PANEL_SMTP_HOST/USER/PASSWORD` + `VPS_PANEL_ALERT_EMAIL_TO` | SMTP，465 隐式 TLS 或其他端口 STARTTLS |

未配置任何渠道时告警只写面板日志并进入拉取队列。Agent 会在心跳响应里发现新版本并自动升级（`VPS_AGENT_NO_UPDATE=1` 可关闭）。

## 演示模式与版本更新

- `VPS_PANEL_DEMO=1`：种子只读演示账号 `demo / demo1234` 与 3 台模拟服务器，登录页显示演示提示。默认关闭，生产环境不要开启。
- 面板每天后台检查 GitHub 最新 Release/Tag，`GET /api/version` 返回当前/最新版本，有新版时顶栏显示更新徽章；`VPS_PANEL_VERSION_CHECK=0` 可关闭检查。
