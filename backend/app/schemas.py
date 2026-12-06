"""API response schemas; compatible with Python 3.9 and Pydantic v2."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ServerInput(BaseModel):
    """Validated mutable server configuration shared by create and update."""

    model_config = {"extra": "forbid"}

    name: str = Field(min_length=1, max_length=100)
    host: str = Field(min_length=1, max_length=255)
    region: str = Field(default="", max_length=100)
    provider: str = Field(default="", max_length=100)
    operating_system: str = Field(default="", max_length=160)
    cpu_model: str = Field(default="", max_length=160)
    cpu_cores: int = Field(default=1, ge=1, le=1024)
    memory_total_gb: float = Field(default=1, gt=0, le=1048576)
    disk_total_gb: float = Field(default=1, gt=0, le=1048576)
    notes: str = Field(default="", max_length=2000)
    tags: list[str] = Field(default_factory=list, max_length=20)


class ServerCreate(ServerInput):
    """Request body for creating a server."""


class ServerUpdate(ServerInput):
    """Request body containing only fields editable from the management form."""



class Metrics(BaseModel):
    cpu_percent: float
    memory_used_gb: float
    memory_total_gb: float
    disk_used_gb: float
    disk_total_gb: float
    network_upload_mb_s: float
    network_download_mb_s: float
    collected_at: datetime


class Server(BaseModel):
    id: str
    name: str
    host: str
    region: str
    provider: str
    operating_system: str
    cpu_model: str
    cpu_cores: int
    created_at: datetime
    updated_at: datetime
    notes: str = ""
    status: Literal["online", "offline", "unknown"]
    uptime: str
    tags: list[str]
    metrics: Metrics


class ServerCreateResponse(Server):
    agent_token: str


class DashboardSummary(BaseModel):
    total_servers: int
    online_servers: int
    offline_servers: int
    average_cpu_percent: float


class HistoryPoint(BaseModel):
    timestamp: datetime
    cpu_percent: float
    memory_percent: float
    disk_percent: float
    network_upload_mb_s: float
    network_download_mb_s: float


class HistoryResponse(BaseModel):
    server_id: str
    range: Literal["1h", "6h", "24h", "7d"]
    points: list[HistoryPoint]


class AgentTokenResponse(BaseModel):
    server_id: str
    token: str
    message: str


class AgentHeartbeat(BaseModel):
    server_id: str
    token: str
    cpu_percent: float = Field(ge=0, le=100)
    memory_used_gb: float = Field(ge=0)
    memory_total_gb: float = Field(gt=0)
    disk_used_gb: float = Field(ge=0)
    disk_total_gb: float = Field(gt=0)
    network_upload_mb_s: float = Field(ge=0)
    network_download_mb_s: float = Field(ge=0)
    operating_system: str = Field(min_length=1, max_length=160)
    cpu_model: str = Field(min_length=1, max_length=160)
    cpu_cores: int = Field(ge=1, le=1024)
    agent_version: str = Field(default="unknown", max_length=32)
    uptime: str = Field(default="unknown", max_length=64)


class AgentHeartbeatResponse(BaseModel):
    server_id: str
    accepted: bool
    collected_at: datetime
