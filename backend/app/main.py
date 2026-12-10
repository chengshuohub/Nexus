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

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.database import dispose_engine
from backend.app.db import DuplicateServerError
from backend.app.providers.factory import DEFAULT_SQLITE_PATH, build_provider
from backend.app.providers.sqlalchemy import SQLAlchemyVpsProvider
from backend.app.schemas import (
    AgentHeartbeat,
    AgentHeartbeatResponse,
    AgentTokenResponse,
    DashboardSummary,
    HistoryResponse,
    LoginRequest,
    Metrics,
    Server,
    ServerCreate,
    ServerCreateResponse,
    ServerUpdate,
)

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"

DATABASE_PATH = DEFAULT_SQLITE_PATH
provider = build_provider()

SESSION_COOKIE = "vps_panel_session"
SESSION_TTL_SECONDS = 7 * 24 * 3600
# Paths reachable without a panel login: health, login itself, and the Agent
# heartbeat (which authenticates with its own per-server token).
PUBLIC_API_PATHS = {"/health", "/api/auth/login", "/api/auth/status", "/api/agents/heartbeat"}


def _panel_password() -> str:
    return os.environ.get("VPS_PANEL_PASSWORD", "")


def _session_token(password: str) -> str:
    expiry = str(int(time.time()) + SESSION_TTL_SECONDS)
    signature = hmac.new(
        hashlib.sha256(password.encode()).digest(), expiry.encode(), hashlib.sha256
    ).hexdigest()
    return "{}.{}".format(expiry, signature)


def _valid_session(request: Request) -> bool:
    password = _panel_password()
    if not password:
        return True  # Auth disabled (local-only use); see README warning.
    token = request.cookies.get(SESSION_COOKIE, "")
    expiry, _, signature = token.partition(".")
    if not expiry.isdigit() or int(expiry) < time.time():
        return False
    expected = hmac.new(
        hashlib.sha256(password.encode()).digest(), expiry.encode(), hashlib.sha256
    ).hexdigest()
    return secrets.compare_digest(signature, expected)


class _RateLimiter:
    """Small in-memory sliding-window limiter keyed by caller identity."""

    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits = defaultdict(deque)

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
        if not _panel_password():
            logger.warning(
                "VPS_PANEL_PASSWORD is not set: panel login is DISABLED. "
                "Set it before exposing the panel beyond localhost."
            )
        yield
    finally:
        if isinstance(provider, SQLAlchemyVpsProvider):
            dispose_engine()


app = FastAPI(title="VPS 管理面板", version="0.2.0", lifespan=lifespan)


@app.middleware("http")
async def security_and_auth(request: Request, call_next):
    if (
        request.url.path.startswith("/api/")
        and request.url.path not in PUBLIC_API_PATHS
        and not _valid_session(request)
    ):
        response = JSONResponse(status_code=401, content={"detail": "Login required"})
    else:
        response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
    )
    return response


app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    """Serve the dashboard page."""
    return FileResponse(str(FRONTEND_DIR / "index.html"))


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


@app.get("/api/auth/status")
def auth_status(request: Request) -> dict:
    return {
        "auth_required": bool(_panel_password()),
        "authenticated": _valid_session(request),
    }


@app.post("/api/auth/login")
def login(payload: LoginRequest, request: Request) -> JSONResponse:
    password = _panel_password()
    if not password:
        return JSONResponse({"authenticated": True, "auth_required": False})
    client = request.client.host if request.client else "unknown"
    if not _login_limiter.allow(client):
        raise HTTPException(status_code=429, detail="Too many login attempts, try later")
    if not secrets.compare_digest(payload.password, password):
        raise HTTPException(status_code=401, detail="Incorrect password")
    response = JSONResponse({"authenticated": True, "auth_required": True})
    response.set_cookie(
        SESSION_COOKIE,
        _session_token(password),
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
    )
    return response


@app.post("/api/auth/logout")
def logout() -> JSONResponse:
    response = JSONResponse({"authenticated": False})
    response.delete_cookie(SESSION_COOKIE)
    return response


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
def create_server(data: ServerCreate) -> ServerCreateResponse:
    """Create a server and return its Agent token once."""
    data = validate_server_input(data)
    if not hasattr(provider, "create_server_with_token"):
        raise HTTPException(status_code=503, detail="Agent token service unavailable")
    try:
        server, token = provider.create_server_with_token(data)
    except DuplicateServerError as error:
        raise HTTPException(status_code=409, detail="A server with this name or IP already exists") from error
    return ServerCreateResponse(**server.model_dump(), agent_token=token)


@app.get("/api/servers/{server_id}", response_model=Server)
def get_server(server_id: str) -> Server:
    """Return a single server or a 404 response."""
    server = provider.get_server(server_id)
    if server is None:
        raise HTTPException(status_code=404, detail="Server not found")
    return server


@app.put("/api/servers/{server_id}", response_model=Server)
def update_server(server_id: str, data: ServerUpdate) -> Server:
    """Update configuration while preserving the existing server ID."""
    data = validate_server_input(data)
    try:
        server = provider.update_server(server_id, data)
    except DuplicateServerError as error:
        raise HTTPException(status_code=409, detail="A server with this name or IP already exists") from error
    if server is None:
        raise HTTPException(status_code=404, detail="Server not found")
    return server


@app.delete("/api/servers/{server_id}")
def delete_server(server_id: str) -> dict:
    """Delete only the requested server row (and its Agent token)."""
    if not provider.delete_server(server_id):
        raise HTTPException(status_code=404, detail="Server not found")
    return {"id": server_id, "deleted": True}


@app.post("/api/servers/{server_id}/agent-token", response_model=AgentTokenResponse)
def rotate_agent_token(server_id: str) -> AgentTokenResponse:
    """Issue a new Agent token; the previous one stops working immediately."""
    if not hasattr(provider, "issue_agent_token"):
        raise HTTPException(status_code=503, detail="Agent token service unavailable")
    token = provider.issue_agent_token(server_id)
    if token is None:
        raise HTTPException(status_code=404, detail="Server not found")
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
    return AgentHeartbeatResponse(server_id=payload.server_id, accepted=True, collected_at=collected_at)


@app.get("/api/servers/{server_id}/metrics/latest", response_model=Metrics)
def latest_metrics(server_id: str) -> Metrics:
    """Return the latest metrics for a server."""
    server = provider.get_server(server_id)
    if server is None:
        raise HTTPException(status_code=404, detail="Server not found")
    return server.metrics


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
