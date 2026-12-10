"""API response schemas; compatible with Python 3.9 and Pydantic v2."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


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
    expires_at: str = Field(default="", max_length=10)  # YYYY-MM-DD
    price: str = Field(default="", max_length=64)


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
    load1: float = 0.0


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
    agent_info: dict = {}
    expires_at: str = ""
    price: str = ""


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
    memory_used_gb: float = 0.0
    load1: float = 0.0


class MonthlyTraffic(BaseModel):
    month: str
    download_gb: float
    upload_gb: float


class HistoryResponse(BaseModel):
    server_id: str
    range: Literal["1h", "6h", "24h", "7d"]
    points: list[HistoryPoint]
    # "agent" = real samples, "simulated" = demo seed data, "empty" = no samples yet.
    source: Literal["agent", "simulated", "empty"] = "agent"


class AgentTokenResponse(BaseModel):
    server_id: str
    token: str
    message: str


class AgentHeartbeat(BaseModel):
    server_id: str = Field(min_length=1, max_length=128)
    token: str = Field(min_length=1, max_length=256)
    cpu_percent: float = Field(ge=0, le=100)
    memory_used_gb: float = Field(ge=0, le=1048576)
    memory_total_gb: float = Field(gt=0, le=1048576)
    disk_used_gb: float = Field(ge=0, le=1048576)
    disk_total_gb: float = Field(gt=0, le=1048576)
    network_upload_mb_s: float = Field(ge=0, le=1048576)
    network_download_mb_s: float = Field(ge=0, le=1048576)
    operating_system: str = Field(min_length=1, max_length=160)
    cpu_model: str = Field(min_length=1, max_length=160)
    cpu_cores: int = Field(ge=1, le=1024)
    agent_version: str = Field(default="unknown", max_length=32)
    uptime: str = Field(default="unknown", max_length=64)
    info: dict = {}

    @model_validator(mode="after")
    def _used_must_not_exceed_total(self) -> "AgentHeartbeat":
        if self.memory_used_gb > self.memory_total_gb:
            raise ValueError("memory_used_gb must not exceed memory_total_gb")
        if self.disk_used_gb > self.disk_total_gb:
            raise ValueError("disk_used_gb must not exceed disk_total_gb")
        return self


class LoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class AgentHeartbeatResponse(BaseModel):
    server_id: str
    accepted: bool
    collected_at: datetime
    agent_latest_version: str = ""
    # Set when an operator pressed "Upgrade Agent" in the panel: the Agent
    # re-downloads itself on this heartbeat even if the version matches.
    force_update: bool = False


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=256)


class UserOut(BaseModel):
    id: int
    username: str
    role: Literal["viewer", "operator", "admin"]
    is_admin: bool = False  # derived from role == "admin"
    created_at: str = ""
    totp_enabled: bool = False


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class RoleUpdate(BaseModel):
    role: Literal["viewer", "operator", "admin"]


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)


class PasswordReset(BaseModel):
    new_password: str = Field(min_length=8, max_length=256)


class AgentTokenRotateRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class TotpEnableRequest(BaseModel):
    code: str = Field(min_length=6, max_length=16)


class TotpDisableRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class ApiTokenCreateRequest(BaseModel):
    name: str = Field(default="API Token", min_length=1, max_length=64)
