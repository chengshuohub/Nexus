"""FastAPI application entry point."""

import ipaddress
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app.database import dispose_engine
from backend.app.db import DuplicateServerError
from backend.app.providers.factory import DEFAULT_SQLITE_PATH, build_provider
from backend.app.providers.sqlalchemy import SQLAlchemyVpsProvider
from backend.app.schemas import AgentHeartbeat, AgentHeartbeatResponse, AgentTokenResponse, DashboardSummary, HistoryResponse, Metrics, Server, ServerCreate, ServerUpdate

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"

DATABASE_PATH = DEFAULT_SQLITE_PATH
provider = build_provider()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        provider.initialize()
        yield
    finally:
        if isinstance(provider, SQLAlchemyVpsProvider):
            dispose_engine()


app = FastAPI(title="VPS 管理面板", version="0.1.0", lifespan=lifespan)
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
    """Simple process health check."""
    return {"status": "ok"}


@app.get("/api/dashboard/summary", response_model=DashboardSummary)
def dashboard_summary() -> DashboardSummary:
    """Return aggregate dashboard values from mock data."""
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
    """Return all configured mock VPS instances."""
    return provider.list_servers()


def validate_server_input(data: ServerCreate) -> ServerCreate:
    for field_name in ("name", "region", "provider", "operating_system", "cpu_model"):
        if not getattr(data, field_name).strip():
            raise HTTPException(status_code=400, detail="{} must not be blank".format(field_name))
    try:
        normalized_ip = str(ipaddress.ip_address(data.host.strip()))
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Invalid IP address") from error
    return data.model_copy(update={"host": normalized_ip})


@app.post("/api/servers", response_model=Server, status_code=201)
def create_server(data: ServerCreate) -> Server:
    """Create one server record without collecting or storing credentials."""
    data = validate_server_input(data)
    try:
        return provider.create_server(data)
    except DuplicateServerError as error:
        raise HTTPException(status_code=409, detail="A server with this name or IP already exists") from error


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
    """Delete only the requested server row."""
    if not provider.delete_server(server_id):
        raise HTTPException(status_code=404, detail="Server not found")
    return {"id": server_id, "deleted": True}


@app.post("/api/servers/{server_id}/agent-token", response_model=AgentTokenResponse)
def issue_agent_token(server_id: str) -> AgentTokenResponse:
    token = provider.issue_agent_token(server_id) if hasattr(provider, "issue_agent_token") else None
    if token is None:
        raise HTTPException(status_code=404, detail="Server not found")
    return AgentTokenResponse(server_id=server_id, token=token, message="Token 仅显示一次，请保存到 Agent 安全配置中")


@app.post("/api/agents/heartbeat", response_model=AgentHeartbeatResponse)
def agent_heartbeat(payload: AgentHeartbeat) -> AgentHeartbeatResponse:
    if not hasattr(provider, "accept_agent_heartbeat"):
        raise HTTPException(status_code=503, detail="Agent provider is unavailable")
    collected_at = provider.accept_agent_heartbeat(payload)
    if collected_at is None:
        raise HTTPException(status_code=401, detail="Invalid Agent token or server")
    return AgentHeartbeatResponse(server_id=payload.server_id, accepted=True, collected_at=collected_at)


@app.get("/api/servers/{server_id}/metrics/latest", response_model=Metrics)
def latest_metrics(server_id: str) -> Metrics:
    """Return the latest mock metrics for a server."""
    server = provider.get_server(server_id)
    if server is None:
        raise HTTPException(status_code=404, detail="Server not found")
    return server.metrics


@app.get("/api/servers/{server_id}/metrics/history", response_model=HistoryResponse)
def server_metrics_history(
    server_id: str,
    range_key: Literal["1h", "6h", "24h", "7d"] = Query(default="1h", alias="range"),
) -> HistoryResponse:
    """Return deterministic simulated history for one server and time range."""
    history = provider.get_history(server_id, range_key)
    if history is None:
        raise HTTPException(status_code=404, detail="Server not found")
    return history
