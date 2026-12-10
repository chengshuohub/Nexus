"""API tests for the mock-backed dashboard."""

from fastapi.testclient import TestClient
from pathlib import Path
import pytest

import backend.app.main as main
from backend.app.db import ServerDatabase
from backend.app.main import app
from backend.app.providers.mock import MockVpsProvider
from backend.app.providers.sqlite import SQLiteVpsProvider

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    database_path = tmp_path / "servers.sqlite3"
    provider = SQLiteVpsProvider(ServerDatabase(database_path), seed_provider=MockVpsProvider())
    provider.initialize()
    monkeypatch.setattr(main, "provider", provider)


def server_payload(**overrides: object) -> dict:
    payload = {
        "name": "new-demo-server",
        "host": "198.51.100.111",
        "region": "Sydney",
        "provider": "Example Hosting",
        "operating_system": "Ubuntu 24.04 LTS",
        "cpu_model": "AMD EPYC 7B12",
        "cpu_cores": 4,
        "memory_total_gb": 8.0,
        "disk_total_gb": 120.0,
        "notes": "API test server",
        "tags": ["test", "demo"],
    }
    payload.update(overrides)
    return payload


def test_health_and_dashboard_summary() -> None:
    assert client.get("/health").json() == {"status": "ok"}
    response = client.get("/api/dashboard/summary")
    assert response.status_code == 200
    assert response.json() == {
        "total_servers": 3,
        "online_servers": 2,
        "offline_servers": 1,
        "average_cpu_percent": 36.0,
    }


def test_server_detail_page_supports_direct_navigation_and_refresh() -> None:
    response = client.get("/servers/vps-sg-01")
    assert response.status_code == 200
    assert "vue.global.prod.js" in response.text
    assert client.get("/").status_code == 200


def test_list_servers_includes_resource_metrics() -> None:
    response = client.get("/api/servers")
    assert response.status_code == 200
    servers = response.json()
    assert len(servers) == 3
    assert {server["status"] for server in servers} == {"online", "offline"}
    assert {"cpu_percent", "memory_used_gb", "disk_used_gb"}.issubset(servers[0]["metrics"])


def test_server_detail_and_latest_metrics() -> None:
    response = client.get("/api/servers/vps-sg-01")
    assert response.status_code == 200
    assert response.json()["name"] == "edge-sg-01"
    assert {"cpu_model", "cpu_cores", "created_at", "updated_at"}.issubset(response.json())
    metrics = client.get("/api/servers/vps-sg-01/metrics/latest")
    assert metrics.status_code == 200
    assert metrics.json()["cpu_percent"] == 23.4
    assert {"network_upload_mb_s", "network_download_mb_s"}.issubset(metrics.json())


def test_missing_server_returns_404() -> None:
    response = client.get("/api/servers/not-real")
    assert response.status_code == 404
    assert response.json()["detail"] == "Server not found"


def test_history_ranges_are_ordered_stable_and_have_chart_fields() -> None:
    expected_counts = {"1h": 61, "6h": 73, "24h": 97, "7d": 169}
    chart_fields = {
        "timestamp", "cpu_percent", "memory_percent", "disk_percent",
        "network_upload_mb_s", "network_download_mb_s",
    }
    for range_key, expected_count in expected_counts.items():
        url = "/api/servers/vps-sg-01/metrics/history?range={}".format(range_key)
        response = client.get(url)
        assert response.status_code == 200
        history = response.json()
        assert history["server_id"] == "vps-sg-01"
        assert history["range"] == range_key
        points = history["points"]
        assert len(points) == expected_count
        timestamps = [point["timestamp"] for point in points]
        assert timestamps == sorted(timestamps)
        assert all(chart_fields.issubset(point) for point in points)
        assert client.get(url).json() == history


def test_missing_server_history_returns_404() -> None:
    response = client.get("/api/servers/not-real/metrics/history?range=1h")
    assert response.status_code == 404
    assert response.json()["detail"] == "Server not found"


def test_invalid_history_range_returns_422() -> None:
    response = client.get("/api/servers/vps-sg-01/metrics/history?range=30d")
    assert response.status_code == 422


def test_history_chart_fields_are_consumed_by_frontend() -> None:
    project_root = Path(__file__).resolve().parents[2]
    detail_script = (project_root / "frontend/assets/js/server-detail.js").read_text(encoding="utf-8")
    for field in (
        "cpu_percent", "memory_percent", "disk_percent",
        "network_upload_mb_s", "network_download_mb_s", "timestamp",
    ):
        assert field in detail_script


def test_create_server_success_and_dashboard_updates() -> None:
    response = client.post("/api/servers", json=server_payload())
    assert response.status_code == 201
    server = response.json()
    assert server["id"].startswith("vps-")
    assert server["status"] == "unknown"
    assert server["notes"] == "API test server"
    summary = client.get("/api/dashboard/summary").json()
    assert summary["total_servers"] == 4
    assert summary["offline_servers"] == 1


def test_duplicate_server_creation_returns_409() -> None:
    payload = server_payload()
    assert client.post("/api/servers", json=payload).status_code == 201
    duplicate = client.post("/api/servers", json=payload)
    assert duplicate.status_code == 409
    assert "already exists" in duplicate.json()["detail"]


def test_invalid_ip_is_rejected_with_400() -> None:
    response = client.post("/api/servers", json=server_payload(host="not-an-ip"))
    assert response.status_code == 400


def test_equivalent_ipv6_addresses_are_detected_as_duplicates() -> None:
    first = client.post("/api/servers", json=server_payload(host="2001:db8::1"))
    assert first.status_code == 201
    assert first.json()["host"] == "2001:db8::1"
    duplicate = client.post("/api/servers", json=server_payload(
        name="alternate-ip-spelling", host="2001:0db8:0:0:0:0:0:1"
    ))
    assert duplicate.status_code == 409


def test_update_server_success_preserves_id_and_updates_detail() -> None:
    created = client.post("/api/servers", json=server_payload()).json()
    updated_payload = server_payload(name="renamed-demo", host="203.0.113.199", notes="updated")
    response = client.put("/api/servers/{}".format(created["id"]), json=updated_payload)
    assert response.status_code == 200
    updated = response.json()
    assert updated["id"] == created["id"]
    assert updated["name"] == "renamed-demo"
    assert updated["host"] == created["host"]  # identity field, not editable
    assert updated["notes"] == "updated"
    detail = client.get("/api/servers/{}".format(created["id"])).json()
    assert detail["name"] == "renamed-demo"
    assert detail["notes"] == "updated"
    assert detail["tags"] == ["test", "demo"]


def test_update_server_accepts_editable_fields_and_preserves_agent_hardware() -> None:
    created = client.post("/api/servers", json=server_payload()).json()
    payload = {
        "name": "edited-name", "host": "203.0.113.88",
        "region": "United States · Los Angeles", "provider": "RackNerd LLC",
        "notes": "manual edit", "tags": ["edge"],
    }
    response = client.put("/api/servers/{}".format(created["id"]), json=payload)
    assert response.status_code == 200
    updated = response.json()
    assert updated["name"] == "edited-name"
    assert updated["host"] == created["host"]
    assert updated["region"] == created["region"]
    assert updated["provider"] == created["provider"]
    assert updated["cpu_model"] == created["cpu_model"]
    assert updated["metrics"]["memory_total_gb"] == created["metrics"]["memory_total_gb"]


def test_update_missing_server_returns_404() -> None:
    response = client.put("/api/servers/not-real", json=server_payload())
    assert response.status_code == 404


def test_delete_server_removes_only_requested_record_and_updates_summary() -> None:
    created = client.post("/api/servers", json=server_payload()).json()
    response = client.delete("/api/servers/{}".format(created["id"]))
    assert response.status_code == 200
    assert response.json() == {"id": created["id"], "deleted": True}
    assert client.get("/api/servers/{}".format(created["id"])).status_code == 404
    remaining = client.get("/api/servers").json()
    assert len(remaining) == 3
    assert {server["id"] for server in remaining} == {"vps-sg-01", "vps-jp-01", "vps-us-01"}
    assert client.get("/api/dashboard/summary").json()["total_servers"] == 3


def test_delete_missing_server_returns_404() -> None:
    assert client.delete("/api/servers/not-real").status_code == 404


def test_database_data_survives_provider_restart_without_reseeding() -> None:
    created = client.post("/api/servers", json=server_payload()).json()
    changed_payload = server_payload(name="persisted-name", host="192.0.2.200")
    client.put("/api/servers/{}".format(created["id"]), json=changed_payload)
    database_path = main.provider.database.path

    restarted = SQLiteVpsProvider(ServerDatabase(database_path), seed_provider=MockVpsProvider())
    restarted.initialize()
    persisted = restarted.get_server(created["id"])

    assert persisted is not None
    assert persisted.id == created["id"]
    assert persisted.name == "persisted-name"
    assert persisted.host == created["host"]
    assert len(restarted.list_servers()) == 4


def test_server_table_stays_empty_after_all_records_are_deleted_and_restarted() -> None:
    provider = main.provider
    for server in provider.list_servers():
        assert provider.delete_server(server.id)
    assert provider.list_servers() == []

    restarted = SQLiteVpsProvider(ServerDatabase(provider.database.path), seed_provider=MockVpsProvider())
    restarted.initialize()
    assert restarted.list_servers() == []


def test_sql_like_input_is_stored_as_data() -> None:
    payload = server_payload(name="x'); DROP TABLE servers; --")
    response = client.post("/api/servers", json=payload)
    assert response.status_code == 201
    assert client.get("/api/servers/{}".format(response.json()["id"])).json()["name"] == payload["name"]
    assert len(client.get("/api/servers").json()) == 4


def test_agent_token_and_heartbeat_store_real_metrics() -> None:
    created_response = client.post("/api/servers", json=server_payload())
    assert created_response.status_code == 201
    created = created_response.json()
    token = created["agent_token"]
    assert "agent_token" not in client.get("/api/servers").json()[0]
    heartbeat = client.post("/api/agents/heartbeat", json={
        "server_id": created["id"], "token": token,
        "cpu_percent": 42.5, "memory_used_gb": 3.0, "memory_total_gb": 8.0,
        "disk_used_gb": 40.0, "disk_total_gb": 120.0,
        "network_upload_mb_s": 1.2, "network_download_mb_s": 8.4,
        "operating_system": "Ubuntu 24.04.3 LTS", "cpu_model": "Agent CPU",
        "cpu_cores": 4, "agent_version": "0.1.0", "uptime": "2h",
    })
    assert heartbeat.status_code == 200
    detail = client.get("/api/servers/{}".format(created["id"])).json()
    assert detail["status"] == "online"
    assert detail["operating_system"] == "Ubuntu 24.04.3 LTS"
    assert detail["metrics"]["cpu_percent"] == 42.5
    assert client.post("/api/agents/heartbeat", json={
        "server_id": created["id"], "token": "wrong", "cpu_percent": 1,
        "memory_used_gb": 1, "memory_total_gb": 2, "disk_used_gb": 1,
        "disk_total_gb": 2, "network_upload_mb_s": 0, "network_download_mb_s": 0,
        "operating_system": "Linux", "cpu_model": "CPU", "cpu_cores": 1,
    }).status_code == 401
