# 参与贡献

感谢参与 Nexus 的开发。本文档说明开发环境、测试方式、代码规范与提交流程。

## 开发环境

要求：Python 3.10 或更高版本（手动部署兼容 3.9.6+，开发建议 3.10+），Git。

```bash
git clone https://github.com/chengshuohub/Nexus.git
cd Nexus
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

启动开发服务：

```bash
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

首次访问进入部署向导，选择 SQLite 即可。开发数据位于 `data/` 目录，该目录不纳入版本控制。

目录结构概览：

| 路径 | 说明 |
|---|---|
| `backend/app/` | FastAPI 后端：接口、认证、告警、数据提供者 |
| `backend/tests/` | pytest 测试 |
| `frontend/` | Vue 3 单页应用（本地 vendored，无构建步骤） |
| `agent/` | 被监控主机 Agent 脚本 |
| `migrations/` | Alembic 数据库迁移 |
| `docs/` | 项目文档 |

## 运行测试

```bash
python -m pytest
```

- 默认仅运行 `backend/tests` 下的单元与接口测试，使用临时 SQLite 数据库，不连接外部服务。
- MySQL 集成测试位于 `backend/integration_tests/`，需显式运行并通过环境变量 `VPS_PANEL_MYSQL_TEST_ADMIN_URL` 提供本机 MySQL 管理连接；未配置时自动跳过。测试只创建并删除自身生成的带固定前缀的临时数据库。
- 前端脚本修改后应做语法检查：`node --check frontend/assets/js/dashboard.js`（及其他改动的 JS 文件）。
- 提交前确保全部测试通过；新增功能应附带测试，修复缺陷应附带回归测试。

## 代码规范

- 后端使用 Python 标准库优先原则：能用标准库实现的不引入新依赖；新增依赖需在 PR 中说明理由。
- 保持单进程假设：不要引入需要多 worker 或外部中间件（如 Redis）的设计，确有必要先开 Issue 讨论。
- 接口参数使用 Pydantic 模型校验，未知字段拒绝（`extra: forbid`）。
- 扩展配置优先存入 `app_metadata`（JSON），避免为小功能增加数据库迁移；确需改表时提供 Alembic 迁移并附测试。
- 敏感信息处理：密码与令牌只存哈希；日志与接口响应中不得出现明文密码、令牌与密钥；错误信息对用户友好，不暴露内部细节。
- 前端无构建步骤：不引入需要打包的框架与语法；新增界面文案必须同时提供中文与英文词条，并检查词条完整性。
- 界面改动应在真实浏览器中验证后再提交，至少覆盖深色与浅色主题各一种。
- 文档与代码同步更新：接口、环境变量或行为变更时，同步修改 `docs/` 下对应文档。

## 提交信息

- 提交信息使用中文，简明描述本次变更的目的，例如「审计日志分页与分类查询」「修复双因素登录动态码输入框不出现」。
- 一次提交只做一件事；无关改动拆分提交。
- 不得将密钥、令牌、真实 IP 与个人部署信息提交到仓库。

## Pull Request 流程

1. 先开 Issue 描述问题或需求（缺陷修复可直接提交 PR 并在描述中说明）。
2. 从 `main` 分支创建功能分支，分支名使用英文小写加连字符，如 `fix/login-rate-limit`、`feat/status-page`。
3. 完成开发与测试，更新相关文档与 `CHANGELOG.md` 的未发布章节。
4. 提交 PR，描述包含：变更内容、动机、测试结果、界面改动的截图（如有）。
5. 根据评审意见修改；保持提交历史清晰，必要时整理提交。
6. 合并后删除功能分支。

## 问题反馈

- 功能建议与缺陷报告请使用 GitHub Issues，附上版本、部署方式、复现步骤与相关日志（注意脱敏）。
- 安全漏洞请勿公开提交 Issue，按《安全说明》中的漏洞报告方式私下报告。
