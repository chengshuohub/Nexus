"""FastAPI application entry point."""

import hashlib
import hmac
import ipaddress
import logging
import os
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Literal, Optional

from fastapi import FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from backend.app.database import dispose_engine
from backend.app.db import DuplicateServerError
from backend.app.providers.factory import DEFAULT_SQLITE_PATH, build_provider
from backend.app.providers.sqlalchemy import SQLAlchemyVpsProvider
from backend.app.auth import (TOKEN_TTL_SECONDS, TokenService, generate_totp_secret,
                              totp_uri, verify_totp)
from backend.app.schemas import (
    AgentHeartbeat,
    AgentHeartbeatResponse,
    AgentTokenResponse,
    DashboardSummary,
    HistoryResponse,
    Metrics,
    MonitorCreate,
    MonitorOut,
    MonthlyTraffic,
    PingCheckCreate,
    PingCheckOut,
    RegisterRequest,
    AgentTokenRotateRequest,
    AlertSettingsRequest,
    ApiTokenCreateRequest,
    TotpDisableRequest,
    TotpEnableRequest,
    PasswordChange,
    PasswordReset,
    RoleUpdate,
    Server,
    ServerCreate,
    ServerCreateResponse,
    ServerOrderRequest,
    ServerUpdate,
    TokenResponse,
    UserOut,
)

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"

DATABASE_PATH = DEFAULT_SQLITE_PATH
provider = build_provider()

PUBLIC_API_PATHS = {
    "/health", "/api/auth/register", "/api/auth/token",
    "/api/auth/status", "/api/agents/heartbeat", "/api/alerts/pending",
    "/api/setup/status", "/api/setup/test", "/api/setup/deploy",
}

def _tokens() -> TokenService:
    return TokenService(provider)


def _current_user(request: Request):
    """Resolve the Bearer JWT to a fresh user record (role changes apply
    immediately), or None."""
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    payload = _tokens().verify(header[7:].strip())
    if payload is None:
        return None
    try:
        return provider.store.get_user_by_id(int(payload["sub"]))
    except (KeyError, ValueError, AttributeError):
        return None


def _auth_enforced() -> bool:
    return hasattr(provider, "auth_enabled") and provider.auth_enabled()


class _RateLimiter:
    """Small in-memory sliding-window limiter keyed by caller identity."""

    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits = defaultdict(deque)

    def peek(self, key: str) -> bool:
        now = time.monotonic()
        hits = self._hits[key]
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        return len(hits) < self.limit

    def record(self, key: str) -> None:
        self._hits[key].append(time.monotonic())

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        hits = self._hits[key]
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True


_login_limiter = _RateLimiter(limit=10, window_seconds=300)
_heartbeat_limiter = _RateLimiter(limit=240, window_seconds=60)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        provider.initialize()
        if hasattr(provider, "seed_admin_from_env"):
            provider.seed_admin_from_env()
        if hasattr(provider, "seed_demo_mode"):
            try:
                provider.seed_demo_mode()
            except Exception:
                logger.exception("demo seed failed")
        try:
            from backend.app.version import start_version_loop

            start_version_loop()
        except Exception:
            pass
        try:
            from backend.app.alerts import start_alert_loop

            start_alert_loop(provider)
        except Exception:
            pass
        if not _auth_enforced():
            logger.warning(
                "No panel users exist yet: login is DISABLED until the first "
                "user registers or VPS_PANEL_ADMIN_PASSWORD is set."
            )
        yield
    finally:
        if isinstance(provider, SQLAlchemyVpsProvider):
            dispose_engine()


AGENT_LATEST_VERSION = "0.3.0"

from backend.app.version import current_version as _panel_version

app = FastAPI(title="Nexus", version=_panel_version(), lifespan=lifespan)


@app.middleware("http")
async def security_and_auth(request: Request, call_next):
    response = None
    if (request.url.path.startswith("/api/")
            and request.url.path not in PUBLIC_API_PATHS
            and not request.url.path.startswith("/api/ping/")):
        if _auth_enforced():
            user = _current_user(request)
            api_token = None
            if user is None and hasattr(provider, "verify_api_token"):
                header = request.headers.get("authorization", "")
                if header.lower().startswith("bearer "):
                    api_token = provider.verify_api_token(header[7:].strip())
                if api_token is not None:
                    # Synthetic read-only identity for external API callers.
                    user = {"id": 0, "username": "api:" + api_token["name"],
                            "role": "viewer", "api_token": True}
            request.state.user = user
            if user is None:
                response = JSONResponse(status_code=401, content={"detail": "Login required"})
            elif api_token is not None and request.method not in ("GET", "HEAD"):
                response = JSONResponse(
                    status_code=403, content={"detail": "API token is read-only"})
            elif request.url.path.startswith("/api/admin/") and user["role"] != "admin":
                response = JSONResponse(status_code=403, content={"detail": "Admin role required"})
            elif (
                request.method not in ("GET", "HEAD")
                and user["role"] == "viewer"
                and request.url.path != "/api/auth/password"
                and not request.url.path.startswith("/api/auth/totp")
            ):
                response = JSONResponse(
                    status_code=403, content={"detail": "Viewer role is read-only"}
                )
    if response is None:
        response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith(("/assets/", "/servers/")):
        response.headers["Cache-Control"] = "no-cache"
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self' 'unsafe-eval'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
    )
    return response


app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    """Serve the dashboard page."""
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.get("/agent/vps_agent.py", include_in_schema=False)
def download_agent() -> FileResponse:
    """Serve the Agent script so target servers can one-line install it."""
    return FileResponse(
        str(PROJECT_ROOT / "agent" / "vps_agent.py"),
        media_type="text/x-python",
        filename="vps_agent.py",
    )


@app.get("/servers/{server_id}", include_in_schema=False)
def server_detail_page(server_id: str) -> FileResponse:
    """Serve the detail shell; the page fetches and validates the server ID."""
    return FileResponse(str(FRONTEND_DIR / "server-detail.html"))


@app.get("/health")
def health() -> dict:
    """Health check that also verifies the database is reachable."""
    try:
        provider.list_servers()
    except Exception as error:
        logger.error("Health check failed: %s", error)
        raise HTTPException(status_code=503, detail="Database unavailable") from error
    return {"status": "ok"}


@app.get("/api/version")
def panel_version() -> dict:
    """Current version + cached GitHub latest (checked daily in background)."""
    from backend.app.version import version_info

    return version_info()


def _actor(request: Request) -> str:
    user = getattr(request.state, "user", None)
    return user["username"] if user else "anonymous"


def _audit(request: Request, action: str, target: str = "") -> None:
    if hasattr(provider, "audit"):
        provider.audit(_actor(request), action, target)


def _user_out(user: dict) -> UserOut:
    totp = False
    if hasattr(provider, "totp_secret"):
        try:
            totp = bool(provider.totp_secret(user["id"]))
        except Exception:
            totp = False
    return UserOut(
        id=user["id"], username=user["username"], role=user["role"],
        is_admin=user["role"] == "admin",
        created_at=str(user.get("created_at", "")),
        totp_enabled=totp,
    )



def _mysql_env(payload: dict) -> dict:
    return {
        "VPS_PANEL_DB_PROVIDER": "mysql",
        "VPS_PANEL_DB_HOST": str(payload.get("host") or "127.0.0.1"),
        "VPS_PANEL_DB_PORT": str(payload.get("port") or 3306),
        "VPS_PANEL_DB_NAME": str(payload.get("database") or "vps_panel"),
        "VPS_PANEL_DB_USER": str(payload.get("username") or ""),
        "VPS_PANEL_DB_PASSWORD": str(payload.get("password") or ""),
    }


def _test_mysql(env: dict) -> None:
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import URL
    url = URL.create("mysql+pymysql", username=env["VPS_PANEL_DB_USER"],
                     password=env["VPS_PANEL_DB_PASSWORD"], host=env["VPS_PANEL_DB_HOST"],
                     port=int(env["VPS_PANEL_DB_PORT"]), database=env["VPS_PANEL_DB_NAME"])
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    finally:
        engine.dispose()


@app.get("/api/setup/status")
def setup_status() -> dict:
    from backend.app.setup_wizard import needs_deploy
    return {"needs_deploy": needs_deploy()}


@app.post("/api/setup/test")
def setup_test(payload: dict) -> dict:
    from backend.app.setup_wizard import needs_deploy
    if not needs_deploy():
        raise HTTPException(status_code=403, detail="Setup is closed")
    if payload.get("provider") == "mysql":
        try:
            _test_mysql(_mysql_env(payload))
        except Exception:
            raise HTTPException(status_code=400, detail="MySQL connection failed")
    return {"ok": True}


@app.post("/api/setup/deploy")
def setup_deploy(payload: dict) -> dict:
    global provider
    from backend.app.setup_wizard import needs_deploy, save_config
    if not needs_deploy():
        raise HTTPException(status_code=403, detail="Setup is closed")
    choice = str(payload.get("provider") or "sqlite").lower()
    if choice == "mysql":
        env = _mysql_env(payload)
        if not env["VPS_PANEL_DB_USER"]:
            raise HTTPException(status_code=400, detail="MySQL username required")
        try:
            _test_mysql(env)
        except Exception:
            raise HTTPException(status_code=400, detail="MySQL connection failed")
        save_config(env)
        # create schema via Alembic, then switch provider live
        try:
            from alembic import command
            from alembic.config import Config
            cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
            cfg.set_main_option("script_location", str(PROJECT_ROOT / "migrations"))
            command.upgrade(cfg, "head")
        except Exception:
            logger.exception("alembic upgrade failed during setup")
            raise HTTPException(status_code=500, detail="Database migration failed")
    elif choice == "sqlite":
        save_config({"VPS_PANEL_DB_PROVIDER": "sqlite"})
    else:
        raise HTTPException(status_code=400, detail="Unknown provider")
    provider = build_provider()
    if hasattr(provider, "initialize"):
        provider.initialize()
    if hasattr(provider, "seed_admin_from_env"):
        provider.seed_admin_from_env()
    return {"ok": True, "provider": choice}


@app.get("/api/auth/status")
def auth_status(request: Request) -> dict:
    user = _current_user(request)
    from backend.app.providers.factory import demo_enabled

    demo = demo_enabled()
    return {
        "auth_required": _auth_enforced(),
        "demo": demo,
        "needs_setup": not demo and not (hasattr(provider, "has_admin") and provider.has_admin()),
        "needs_deploy": __import__("backend.app.setup_wizard", fromlist=["needs_deploy"]).needs_deploy(),
        "authenticated": user is not None,
        "user": _user_out(user).model_dump() if user else None,
    }


@app.post("/api/auth/register", response_model=UserOut, status_code=201)
def register(payload: RegisterRequest, request: Request) -> UserOut:
    client = request.client.host if request.client else "unknown"
    if not _login_limiter.allow("register:" + client):
        raise HTTPException(status_code=429, detail="Too many attempts, try later")
    if hasattr(provider, "has_admin") and provider.has_admin():
        raise HTTPException(status_code=403, detail="Registration is closed")
    user = provider.register_user(payload.username.strip(), payload.password)
    if user is None:
        raise HTTPException(status_code=409, detail="Username already exists")
    _audit(request, "创建用户", user["username"])
    return _user_out(user)


@app.post("/api/auth/token", response_model=TokenResponse)
def login_for_token(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    grant_type: str = Form(default="password"),
    totp: str = Form(default=""),
) -> TokenResponse:
    """OAuth2 resource-owner password flow, plus TOTP when the user bound it."""
    if grant_type != "password":
        raise HTTPException(status_code=400, detail="Unsupported grant_type")
    client = request.client.host if request.client else "unknown"
    if not _login_limiter.peek(client):
        raise HTTPException(status_code=429, detail="Too many login attempts, try later")
    name = username.strip()
    user = provider.authenticate_user(name, password)
    if user is None:
        _login_limiter.record(client)
        if hasattr(provider, "audit"):
            provider.audit(name, "登录失败", client)
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    secret = provider.totp_secret(user["id"]) if hasattr(provider, "totp_secret") else None
    if secret and not verify_totp(secret, totp):
        if totp.strip():
            _login_limiter.record(client)
        if hasattr(provider, "audit"):
            provider.audit(name, "登录失败", client + " totp")
        detail = "totp code required" if not totp.strip() else "totp code incorrect"
        raise HTTPException(status_code=401, detail=detail)
    if hasattr(provider, "audit"):
        provider.audit(name, "登录成功", client)
    return TokenResponse(
        access_token=_tokens().issue(user),
        expires_in=TOKEN_TTL_SECONDS,
        user=_user_out(user),
    )


@app.get("/api/auth/me", response_model=UserOut)
def me(request: Request) -> UserOut:
    user = _current_user(request)
    if user is None:
        raise HTTPException(status_code=401, detail="Login required")
    return _user_out(user)


@app.get("/api/auth/totp")
def totp_status(request: Request) -> dict:
    current = getattr(request.state, "user", None)
    if not current or current.get("api_token"):
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"enabled": bool(provider.totp_secret(current["id"]))}


@app.post("/api/auth/totp/setup")
def totp_setup(request: Request) -> dict:
    """Generate a pending secret; it only activates after a valid code."""
    current = getattr(request.state, "user", None)
    if not current or current.get("api_token"):
        raise HTTPException(status_code=401, detail="Not authenticated")
    if provider.totp_secret(current["id"]):
        raise HTTPException(status_code=409, detail="TOTP already enabled")
    secret = generate_totp_secret()
    provider.set_totp_pending(current["id"], secret)
    return {"secret": secret, "otpauth_uri": totp_uri(secret, current["username"])}


@app.post("/api/auth/totp/enable")
def totp_enable(payload: TotpEnableRequest, request: Request) -> dict:
    current = getattr(request.state, "user", None)
    if not current or current.get("api_token"):
        raise HTTPException(status_code=401, detail="Not authenticated")
    pending = provider.totp_pending_secret(current["id"])
    if not pending:
        raise HTTPException(status_code=400, detail="No pending totp setup")
    if not verify_totp(pending, payload.code):
        raise HTTPException(status_code=401, detail="totp code incorrect")
    provider.enable_totp(current["id"])
    _audit(request, "绑定双因素认证", current["username"])
    return {"ok": True, "enabled": True}


@app.delete("/api/auth/totp")
def totp_disable(payload: TotpDisableRequest, request: Request) -> dict:
    current = getattr(request.state, "user", None)
    if not current or current.get("api_token"):
        raise HTTPException(status_code=401, detail="Not authenticated")
    if provider.authenticate_user(current["username"], payload.password) is None:
        raise HTTPException(status_code=401, detail="Incorrect password")
    provider.disable_totp(current["id"])
    _audit(request, "解绑双因素认证", current["username"])
    return {"ok": True, "enabled": False}


@app.post("/api/admin/api-tokens", status_code=201)
def admin_create_api_token(payload: ApiTokenCreateRequest, request: Request) -> dict:
    entry, token = provider.create_api_token(payload.name, _actor(request))
    _audit(request, "生成 API Token", entry["name"])
    return {**entry, "token": token,
            "message": "Token shown once; store it now."}


@app.get("/api/admin/api-tokens")
def admin_list_api_tokens() -> list:
    return provider.list_api_tokens()


@app.delete("/api/admin/api-tokens/{token_id}")
def admin_revoke_api_token(token_id: str, request: Request) -> dict:
    if not provider.revoke_api_token(token_id):
        raise HTTPException(status_code=404, detail="API token not found")
    _audit(request, "撤销 API Token", token_id)
    return {"ok": True}


@app.post("/api/admin/users", response_model=UserOut, status_code=201)
def admin_create_user(payload: RegisterRequest, request: Request) -> UserOut:
    """Admin creates a viewer-only account for someone else."""
    user = provider.admin_create_user(payload.username.strip(), payload.password)
    if user is None:
        raise HTTPException(status_code=409, detail="Username already exists")
    _audit(request, "创建用户", user["username"])
    return _user_out(user)


@app.put("/api/auth/password")
def change_own_password(payload: PasswordChange, request: Request) -> dict:
    current = getattr(request.state, "user", None)
    if current is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if provider.authenticate_user(current["username"], payload.current_password) is None:
        raise HTTPException(status_code=401, detail="Incorrect current password")
    provider.set_user_password(current["id"], payload.new_password)
    _audit(request, "修改自己的密码", current["username"])
    return {"ok": True}


@app.put("/api/admin/users/{user_id}/password")
def admin_reset_password(user_id: int, payload: PasswordReset, request: Request) -> dict:
    if provider.get_user_by_id(user_id) is None:
        raise HTTPException(status_code=404, detail="User not found")
    target = provider.get_user_by_id(user_id)
    provider.set_user_password(user_id, payload.new_password)
    _audit(request, "重置用户密码", target["username"] if target else str(user_id))
    return {"ok": True}


@app.get("/api/alerts/pending")
def pull_pending_alerts(request: Request) -> list:
    """Pull queued alerts with a shared key (for Muse -> Telegram relay)."""
    import os as _os
    import secrets as _secrets

    expected = _os.environ.get("VPS_PANEL_ALERT_PULL_KEY", "")
    provided = request.headers.get("x-alert-key", "")
    if not expected or not _secrets.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid alert key")
    return provider.pull_alerts()


@app.post("/api/admin/alerts/test")
def test_alert() -> dict:
    provider.queue_alert("✅ VPS 面板告警测试：通道已接通")
    return {"ok": True}


@app.get("/api/admin/alert-settings")
def get_alert_settings() -> dict:
    """Effective alert config (panel settings over env fallback).

    Admin-only via the /api/admin/ middleware rule; the SMTP password
    is reported only as has_smtp_password, never in plaintext.
    """
    from backend.app.alerts import public_alert_settings

    return public_alert_settings(provider)


@app.put("/api/admin/alert-settings")
def put_alert_settings(payload: AlertSettingsRequest, request: Request) -> dict:
    from backend.app.alerts import save_alert_settings

    result = save_alert_settings(provider, payload.model_dump(exclude_unset=True))
    _audit(request, "修改告警设置", "")
    return result


@app.post("/api/admin/alert-settings/test")
def test_alert_settings() -> dict:
    """Send a test alert to every configured channel; per-channel result."""
    from backend.app.alerts import send_test_alert

    return {"results": send_test_alert(provider)}


@app.get("/api/admin/backup")
def admin_backup() -> dict:
    """Export servers, users (no password hashes) and audit log as JSON."""
    from datetime import datetime, timezone
    servers = [s.model_dump(mode="json") for s in provider.list_servers()]
    users = [_user_out(u).model_dump() for u in provider.list_users()] if hasattr(provider, "list_users") else []
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "servers": servers,
        "users": users,
        "audit": provider.audit_log() if hasattr(provider, "audit_log") else [],
    }


AUDIT_CATEGORIES = ("login", "server", "user", "security", "monitor", "other")


def _audit_category(action: str) -> str:
    """Classify an audit action by keyword for filtered querying."""
    a = action or ""
    if "登录" in a:
        return "login"
    if "双因素" in a or "API Token" in a or "告警设置" in a:
        return "security"
    if "服务探活" in a or "心跳监测" in a:
        return "monitor"
    if "用户" in a or "角色" in a or "密码" in a:
        return "user"
    if "服务器" in a or "Agent" in a:
        return "server"
    return "other"


@app.get("/api/admin/audit")
def admin_audit(page: int = 1, page_size: int = 20,
                category: Optional[str] = None) -> dict:
    """Paginated audit log, optionally filtered by category.

    Categories: login / server / user / security / monitor / other.
    ``categories`` counts always cover the full (unfiltered) log.
    """
    entries = provider.audit_log() if hasattr(provider, "audit_log") else []
    counts = {name: 0 for name in AUDIT_CATEGORIES}
    tagged = []
    for entry in entries:
        cat = _audit_category(entry.get("action", ""))
        counts[cat] += 1
        tagged.append({**entry, "category": cat})
    if category and category != "all":
        if category not in AUDIT_CATEGORIES:
            raise HTTPException(status_code=400, detail="Unknown audit category")
        tagged = [e for e in tagged if e["category"] == category]
    page = max(1, page)
    page_size = max(1, min(100, page_size))
    start = (page - 1) * page_size
    return {
        "items": tagged[start:start + page_size],
        "total": len(tagged),
        "page": page,
        "page_size": page_size,
        "categories": counts,
    }


@app.get("/api/dashboard/trend")
def dashboard_trend(range: str = "24h") -> list:
    return provider.aggregate_trend(range)


@app.get("/api/admin/users", response_model=list[UserOut])
def admin_list_users() -> list[UserOut]:
    return [_user_out(user) for user in provider.list_users()]


@app.delete("/api/admin/users/{user_id}")
def admin_delete_user(user_id: int, request: Request) -> dict:
    current = getattr(request.state, "user", None)
    if current and current["id"] == user_id:
        raise HTTPException(status_code=400, detail="Cannot delete yourself")
    target = provider.get_user_by_id(user_id) if hasattr(provider, "get_user_by_id") else None
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    if target["role"] == "admin" and sum(
        1 for u in provider.list_users() if u["role"] == "admin"
    ) <= 1:
        raise HTTPException(status_code=400, detail="Cannot delete the last admin")
    provider.delete_user(user_id)
    _audit(request, "删除用户", target["username"])
    return {"ok": True}


@app.put("/api/admin/users/{user_id}/role", response_model=UserOut)
def admin_set_role(user_id: int, payload: RoleUpdate, request: Request) -> UserOut:
    current = _current_user(request)
    if current is not None and current["id"] == user_id and payload.role != "admin":
        raise HTTPException(status_code=400, detail="You cannot demote yourself")
    if not provider.set_user_role(user_id, payload.role):
        raise HTTPException(status_code=404, detail="User not found")
    target = provider.store.get_user_by_id(user_id)
    _audit(request, "修改用户角色", "{} → {}".format(target["username"], payload.role))
    return _user_out(target)


@app.get("/api/dashboard/summary", response_model=DashboardSummary)
def dashboard_summary() -> DashboardSummary:
    """Return aggregate dashboard values."""
    servers = provider.list_servers()
    online = [server for server in servers if server.status == "online"]
    average_cpu = round(sum(server.metrics.cpu_percent for server in online) / len(online), 1) if online else 0.0
    return DashboardSummary(
        total_servers=len(servers),
        online_servers=len(online),
        offline_servers=sum(1 for server in servers if server.status == "offline"),
        average_cpu_percent=average_cpu,
    )


@app.get("/api/servers", response_model=list[Server])
def list_servers() -> list[Server]:
    """Return all configured VPS instances."""
    return provider.list_servers()


def validate_server_input(data):
    for field_name in ("name",):
        if not getattr(data, field_name).strip():
            raise HTTPException(status_code=400, detail="{} must not be blank".format(field_name))
    try:
        normalized_ip = str(ipaddress.ip_address(data.host.strip()))
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Invalid IP address") from error
    return data.model_copy(update={"host": normalized_ip})


@app.post("/api/servers", response_model=ServerCreateResponse, status_code=201)
def create_server(data: ServerCreate, request: Request) -> ServerCreateResponse:
    """Create a server and return its Agent token once."""
    data = validate_server_input(data)
    if not hasattr(provider, "create_server_with_token"):
        raise HTTPException(status_code=503, detail="Agent token service unavailable")
    try:
        server, token = provider.create_server_with_token(data)
    except DuplicateServerError as error:
        raise HTTPException(status_code=409, detail="A server with this name or IP already exists") from error
    _audit(request, "添加服务器", server.name)
    return ServerCreateResponse(**server.model_dump(), agent_token=token)


@app.put("/api/servers/order")
def reorder_servers(payload: ServerOrderRequest, request: Request) -> dict:
    """Persist drag-and-drop server order (ids in display order)."""
    if not hasattr(provider, "set_server_order"):
        raise HTTPException(status_code=503, detail="Ordering unavailable")
    order = provider.set_server_order(payload.ids)
    _audit(request, "调整服务器顺序", "{} 台".format(len(order)))
    return {"ok": True, "ids": order}


@app.get("/api/servers/{server_id}", response_model=Server)
def get_server(server_id: str) -> Server:
    """Return a single server or a 404 response."""
    server = provider.get_server(server_id)
    if server is None:
        raise HTTPException(status_code=404, detail="Server not found")
    return server


@app.put("/api/servers/{server_id}", response_model=Server)
def update_server(server_id: str, data: ServerUpdate, request: Request) -> Server:
    """Update configuration while preserving the existing server ID."""
    before = provider.get_server(server_id)
    data = validate_server_input(data)
    try:
        server = provider.update_server(server_id, data)
    except DuplicateServerError as error:
        raise HTTPException(status_code=409, detail="A server with this name or IP already exists") from error
    if server is None:
        raise HTTPException(status_code=404, detail="Server not found")
    if before is not None and before.name != server.name:
        _audit(request, "重命名服务器", "{} → {}".format(before.name, server.name))
    else:
        _audit(request, "编辑服务器", server.name)
    return server


@app.delete("/api/servers/{server_id}")
def delete_server(server_id: str, request: Request) -> dict:
    """Delete only the requested server row (and its Agent token)."""
    if not provider.delete_server(server_id):
        raise HTTPException(status_code=404, detail="Server not found")
    _audit(request, "删除服务器", server_id)
    return {"id": server_id, "deleted": True}


@app.post("/api/servers/{server_id}/agent-token", response_model=AgentTokenResponse)
def rotate_agent_token(
    server_id: str, payload: AgentTokenRotateRequest, request: Request
) -> AgentTokenResponse:
    """Issue a new Agent token; the previous one stops working immediately.

    Requires re-entering the current account password so a stray click or a
    borrowed session cannot silently break a running Agent.
    """
    current = getattr(request.state, "user", None)
    if current is not None and provider.authenticate_user(
        current["username"], payload.password
    ) is None:
        raise HTTPException(status_code=401, detail="Incorrect password")
    if not hasattr(provider, "issue_agent_token"):
        raise HTTPException(status_code=503, detail="Agent token service unavailable")
    token = provider.issue_agent_token(server_id)
    if token is None:
        raise HTTPException(status_code=404, detail="Server not found")
    _audit(request, "重置 Agent Token", server_id)
    return AgentTokenResponse(
        server_id=server_id,
        token=token,
        message="Token shown once; the previous token no longer works.",
    )


@app.delete("/api/servers/{server_id}/agent-token")
def revoke_agent_token(server_id: str) -> dict:
    """Revoke the Agent token so the Agent can no longer report."""
    if not hasattr(provider, "revoke_agent_token") or not provider.revoke_agent_token(server_id):
        raise HTTPException(status_code=404, detail="Server not found")
    return {"id": server_id, "revoked": True}


@app.post("/api/servers/{server_id}/agent-upgrade")
def request_agent_upgrade(server_id: str, request: Request) -> dict:
    """Queue a forced Agent self-update, delivered on its next heartbeat."""
    if not hasattr(provider, "request_agent_upgrade") or not provider.request_agent_upgrade(server_id):
        raise HTTPException(status_code=404, detail="Server not found")
    _audit(request, "升级 Agent", server_id)
    return {"id": server_id, "upgrade_queued": True}


@app.post("/api/agents/heartbeat", response_model=AgentHeartbeatResponse)
def agent_heartbeat(payload: AgentHeartbeat, request: Request) -> AgentHeartbeatResponse:
    if not hasattr(provider, "accept_agent_heartbeat"):
        raise HTTPException(status_code=503, detail="Agent provider is unavailable")
    client = request.client.host if request.client else "unknown"
    if not _heartbeat_limiter.allow("{}:{}".format(client, payload.server_id)):
        raise HTTPException(status_code=429, detail="Heartbeat rate limit exceeded")
    collected_at = provider.accept_agent_heartbeat(payload)
    if collected_at is None:
        raise HTTPException(status_code=401, detail="Invalid Agent token or server")
    force_update = bool(
        hasattr(provider, "consume_agent_upgrade")
        and provider.consume_agent_upgrade(payload.server_id)
    )
    return AgentHeartbeatResponse(server_id=payload.server_id, accepted=True, collected_at=collected_at, agent_latest_version=AGENT_LATEST_VERSION, force_update=force_update)


@app.get("/api/servers/{server_id}/metrics/latest", response_model=Metrics)
def latest_metrics(server_id: str) -> Metrics:
    """Return the latest metrics for a server."""
    server = provider.get_server(server_id)
    if server is None:
        raise HTTPException(status_code=404, detail="Server not found")
    return server.metrics


@app.get("/api/servers/{server_id}/traffic/monthly", response_model=list[MonthlyTraffic])
def server_monthly_traffic(server_id: str) -> list:
    result = provider.monthly_traffic(server_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Server not found")
    return result


@app.get("/api/servers/{server_id}/metrics/history", response_model=HistoryResponse)
def server_metrics_history(
    server_id: str,
    range_key: Literal["1h", "6h", "24h", "7d"] = Query(default="1h", alias="range"),
) -> HistoryResponse:
    """Return downsampled history for one server and time range."""
    history = provider.get_history(server_id, range_key)
    if history is None:
        raise HTTPException(status_code=404, detail="Server not found")
    return history


@app.get("/api/servers/{server_id}/history.csv")
def server_history_csv(
    server_id: str,
    range_key: Literal["1h", "6h", "24h", "7d"] = Query(default="24h", alias="range"),
) -> PlainTextResponse:
    """Download downsampled history as CSV (same data as the charts)."""
    import csv
    import io

    history = provider.get_history(server_id, range_key)
    if history is None:
        raise HTTPException(status_code=404, detail="Server not found")
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["timestamp", "cpu_percent", "memory_percent", "disk_percent",
                     "memory_used_gb", "network_download_mb_s",
                     "network_upload_mb_s", "load1"])
    for point in history.points:
        writer.writerow([
            point.timestamp.isoformat(), point.cpu_percent, point.memory_percent,
            point.disk_percent, point.memory_used_gb,
            point.network_download_mb_s, point.network_upload_mb_s, point.load1,
        ])
    filename = "{}-history-{}.csv".format(server_id, range_key)
    return PlainTextResponse(
        buffer.getvalue(), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="{}"'.format(filename)},
    )


def _validate_monitor_target(type_: str, target: str) -> str:
    target = target.strip()
    if type_ == "http":
        if not (target.startswith("http://") or target.startswith("https://")):
            raise HTTPException(status_code=400, detail="HTTP monitor target must be a URL")
    else:
        host, sep, port = target.rpartition(":")
        if not sep or not host.strip() or not port.isdigit() or not (1 <= int(port) <= 65535):
            raise HTTPException(status_code=400, detail="TCP monitor target must be host:port")
    return target


@app.get("/api/monitors", response_model=list[MonitorOut])
def list_monitors() -> list:
    return provider.list_monitors() if hasattr(provider, "list_monitors") else []


@app.post("/api/monitors", response_model=MonitorOut, status_code=201)
def create_monitor(payload: MonitorCreate, request: Request) -> dict:
    target = _validate_monitor_target(payload.type, payload.target)
    entry = provider.create_monitor(
        payload.name, payload.type, target, payload.interval_minutes)
    _audit(request, "添加服务探活", entry["name"])
    return entry


@app.delete("/api/monitors/{monitor_id}")
def delete_monitor(monitor_id: str, request: Request) -> dict:
    if not provider.delete_monitor(monitor_id):
        raise HTTPException(status_code=404, detail="Monitor not found")
    _audit(request, "删除服务探活", monitor_id)
    return {"id": monitor_id, "deleted": True}


@app.get("/api/checks", response_model=list[PingCheckOut])
def list_ping_checks() -> list:
    return provider.list_ping_checks() if hasattr(provider, "list_ping_checks") else []


@app.post("/api/checks", response_model=PingCheckOut, status_code=201)
def create_ping_check(payload: PingCheckCreate, request: Request) -> dict:
    entry = provider.create_ping_check(payload.name, payload.period_minutes)
    _audit(request, "添加心跳监测", entry["name"])
    return entry


@app.delete("/api/checks/{check_id}")
def delete_ping_check(check_id: str, request: Request) -> dict:
    if not provider.delete_ping_check(check_id):
        raise HTTPException(status_code=404, detail="Ping check not found")
    _audit(request, "删除心跳监测", check_id)
    return {"id": check_id, "deleted": True}


@app.get("/api/ping/{token}")
def ping_check(token: str, request: Request) -> dict:
    """Public dead-man's-switch endpoint: cron jobs curl this to stay alive."""
    client = request.client.host if request.client else "unknown"
    if not _heartbeat_limiter.allow("ping:" + client):
        raise HTTPException(status_code=429, detail="Ping rate limit exceeded")
    entry = provider.ping_check(token) if hasattr(provider, "ping_check") else None
    if entry is None:
        raise HTTPException(status_code=404, detail="Unknown ping token")
    return {"ok": True, "name": entry["name"], "last_ping_at": entry["last_ping_at"]}
