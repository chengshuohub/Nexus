"""Regression tests for auth, token lifecycle, offline detection and history."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import backend.app.main as main
from backend.app.db import ServerDatabase
from backend.app.main import app
from backend.app.providers.mock import MockVpsProvider
from backend.app.providers.sqlite import SQLiteVpsProvider
from backend.app.schemas import Metrics


@pytest.fixture(autouse=True)
def isolated_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    provider = SQLiteVpsProvider(
        ServerDatabase(tmp_path / "servers.sqlite3"), seed_provider=MockVpsProvider()
    )
    provider.initialize()
    monkeypatch.setattr(main, "provider", provider)
    monkeypatch.delenv("VPS_PANEL_PASSWORD", raising=False)
    return provider


def create_server(client: TestClient) -> dict:
    response = client.post(
        "/api/servers", json={"name": "lifecycle", "host": "203.0.113.77"}
    )
    assert response.status_code == 201
    return response.json()


def heartbeat(client: TestClient, server_id: str, token: str, **overrides) -> object:
    payload = {
        "server_id": server_id, "token": token, "cpu_percent": 10,
        "memory_used_gb": 1, "memory_total_gb": 2, "disk_used_gb": 5,
        "disk_total_gb": 20, "network_upload_mb_s": 0.1,
        "network_download_mb_s": 0.2, "operating_system": "Linux",
        "cpu_model": "CPU", "cpu_cores": 2,
    }
    payload.update(overrides)
    return client.post("/api/agents/heartbeat", json=payload)


def test_panel_password_protects_api_but_not_heartbeat(monkeypatch) -> None:
    monkeypatch.setenv("VPS_PANEL_PASSWORD", "correct-horse")
    client = TestClient(app)
    assert client.get("/api/servers").status_code == 401
    assert client.get("/health").status_code == 200
    # Heartbeat uses its own token auth, not the panel login.
    response = heartbeat(client, "missing", "whatever")
    assert response.status_code == 401
    assert "Agent token" in response.json()["detail"]
    assert client.post("/api/auth/login", json={"password": "wrong"}).status_code == 401
    assert client.post(
        "/api/auth/login", json={"password": "correct-horse"}
    ).status_code == 200
    assert client.get("/api/servers").status_code == 200


def test_security_headers_present() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_agent_token_rotation_and_revocation() -> None:
    client = TestClient(app)
    created = create_server(client)
    old_token = created["agent_token"]
    assert heartbeat(client, created["id"], old_token).status_code == 200

    rotated = client.post("/api/servers/{}/agent-token".format(created["id"]))
    assert rotated.status_code == 200
    new_token = rotated.json()["token"]
    assert new_token != old_token
    assert heartbeat(client, created["id"], old_token).status_code == 401
    assert heartbeat(client, created["id"], new_token).status_code == 200

    assert client.delete(
        "/api/servers/{}/agent-token".format(created["id"])
    ).status_code == 200
    assert heartbeat(client, created["id"], new_token).status_code == 401
    assert client.post("/api/servers/missing/agent-token").status_code == 404


def test_server_goes_offline_when_agent_stops_reporting(isolated_database) -> None:
    client = TestClient(app)
    created = create_server(client)
    assert heartbeat(client, created["id"], created["agent_token"]).status_code == 200
    assert client.get("/api/servers/{}".format(created["id"])).json()["status"] == "online"

    stored = isolated_database.store.get_server(created["id"])
    stale = stored.model_copy(update={
        "metrics": stored.metrics.model_copy(
            update={"collected_at": datetime.now(timezone.utc) - timedelta(hours=1)}
        )
    })
    isolated_database.store.update_server(stale)
    assert client.get("/api/servers/{}".format(created["id"])).json()["status"] == "offline"
    summary = client.get("/api/dashboard/summary").json()
    assert summary["offline_servers"] >= 1


def test_history_source_distinguishes_simulated_from_real() -> None:
    client = TestClient(app)
    created = create_server(client)
    real = client.get(
        "/api/servers/{}/metrics/history?range=1h".format(created["id"])
    ).json()
    assert real["source"] == "empty"
    assert real["points"] == []
    demo = client.get("/api/servers/vps-sg-01/metrics/history?range=1h").json()
    assert demo["source"] == "simulated"
    assert len(demo["points"]) == 61


def test_history_is_downsampled(isolated_database) -> None:
    client = TestClient(app)
    created = create_server(client)
    now = datetime.now(timezone.utc)
    for index in range(600):
        isolated_database.record_history(created["id"], Metrics(
            cpu_percent=50, memory_used_gb=1, memory_total_gb=2,
            disk_used_gb=5, disk_total_gb=20, network_upload_mb_s=1,
            network_download_mb_s=2,
            collected_at=now - timedelta(seconds=index * 40),
        ))
    history = client.get(
        "/api/servers/{}/metrics/history?range=7d".format(created["id"])
    ).json()
    assert history["source"] == "agent"
    assert 0 < len(history["points"]) <= 169


def test_heartbeat_rejects_used_greater_than_total() -> None:
    client = TestClient(app)
    created = create_server(client)
    response = heartbeat(
        client, created["id"], created["agent_token"],
        memory_used_gb=99, memory_total_gb=2,
    )
    assert response.status_code == 422


def test_delete_server_removes_agent_token_metadata(isolated_database) -> None:
    client = TestClient(app)
    created = create_server(client)
    assert isolated_database.get_metadata("agent:" + created["id"]) is not None
    assert client.delete("/api/servers/{}".format(created["id"])).status_code == 200
    assert isolated_database.get_metadata("agent:" + created["id"]) is None
