"""Service monitors, ping checks (dead man's switch), traffic quota alerts."""

import json
import socket
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import backend.app.alerts as alerts
import backend.app.main as main
from backend.app.db import ServerDatabase
from backend.app.main import app
from backend.app.providers.mock import MockVpsProvider
from backend.app.providers.sqlite import SQLiteVpsProvider


@pytest.fixture(autouse=True)
def isolated_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    provider = SQLiteVpsProvider(
        ServerDatabase(tmp_path / "servers.sqlite3"), seed_provider=MockVpsProvider()
    )
    provider.initialize()
    monkeypatch.setattr(main, "provider", provider)
    main._login_limiter._hits.clear()
    alerts._state.clear()
    monkeypatch.delenv("VPS_PANEL_PASSWORD", raising=False)
    monkeypatch.delenv("VPS_PANEL_ADMIN_PASSWORD", raising=False)
    return provider


def admin_client():
    client = TestClient(app)
    assert client.post("/api/auth/register", json={
        "username": "root", "password": "root-pass-123"}).status_code == 201
    token = client.post("/api/auth/token", data={
        "username": "root", "password": "root-pass-123",
        "grant_type": "password"}).json()["access_token"]
    client.headers["Authorization"] = "Bearer " + token
    return client


def test_monitor_crud_and_validation(isolated_database):
    client = admin_client()
    bad = client.post("/api/monitors", json={
        "name": "x", "type": "http", "target": "example.com", "interval_minutes": 5})
    assert bad.status_code == 400
    bad_tcp = client.post("/api/monitors", json={
        "name": "x", "type": "tcp", "target": "example.com", "interval_minutes": 5})
    assert bad_tcp.status_code == 400
    created = client.post("/api/monitors", json={
        "name": "blog", "type": "tcp", "target": "127.0.0.1:9", "interval_minutes": 1})
    assert created.status_code == 201
    monitor = created.json()
    assert monitor["status"] == "unknown"
    assert [m["id"] for m in client.get("/api/monitors").json()] == [monitor["id"]]
    # probe runs in check_once and records down + queues one alert
    sent = alerts.check_once(isolated_database)
    assert any("服务探活失败" in s for s in sent)
    listed = client.get("/api/monitors").json()[0]
    assert listed["status"] == "down" and listed["last_checked_at"]
    # not due again within the interval: no duplicate alert
    assert alerts.check_once(isolated_database) == []
    assert client.delete("/api/monitors/" + monitor["id"]).status_code == 200
    assert client.get("/api/monitors").json() == []


def test_monitor_tcp_up_and_recovery(isolated_database):
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]
    threading.Thread(target=lambda: server.accept(), daemon=True).start()
    try:
        entry = isolated_database.create_monitor(
            "local", "tcp", "127.0.0.1:{}".format(port), 1)
        sent = alerts.check_once(isolated_database)
        assert not any("探活" in s for s in sent)
        listed = isolated_database.list_monitors()[0]
        assert listed["status"] == "up" and listed["latency_ms"] >= 0
        assert entry["id"] == listed["id"]
    finally:
        server.close()


def test_ping_check_lifecycle_and_overdue_alert(isolated_database):
    client = admin_client()
    created = client.post("/api/checks", json={"name": "backup", "period_minutes": 60})
    assert created.status_code == 201
    check = created.json()
    assert check["status"] == "waiting"
    assert check["ping_path"].startswith("/api/ping/")
    # public ping, no auth header needed
    anon = TestClient(app)
    assert anon.get(check["ping_path"]).status_code == 200
    assert anon.get("/api/ping/nope").status_code == 404
    listed = client.get("/api/checks").json()[0]
    assert listed["status"] == "ok" and listed["last_ping_at"]
    # simulate overdue: backdate last ping beyond the period
    checks = json.loads(isolated_database.store.get_metadata("ping-checks"))
    checks[0]["last_ping_at"] = (
        datetime.now(timezone.utc) - timedelta(minutes=61)).isoformat()
    isolated_database.store.set_metadata("ping-checks", json.dumps(checks))
    assert client.get("/api/checks").json()[0]["status"] == "overdue"
    sent = alerts.check_once(isolated_database)
    assert any("心跳监测超时" in s for s in sent)
    assert alerts.check_once(isolated_database) == []  # once only
    # ping again -> recovery alert
    assert anon.get(check["ping_path"]).status_code == 200
    sent = alerts.check_once(isolated_database)
    assert any("心跳监测恢复" in s for s in sent)
    assert client.delete("/api/checks/" + check["id"]).status_code == 200


def test_traffic_quota_alerts(isolated_database):
    client = admin_client()
    created = client.post("/api/servers", json={
        "name": "quota-box", "host": "203.0.113.9", "monthly_quota_gb": 100})
    assert created.status_code == 201
    server_id = created.json()["id"]
    assert created.json()["monthly_quota_gb"] == 100
    today = date.today().isoformat()
    isolated_database.store.set_metadata("traffic-daily:" + server_id, json.dumps({
        today: {"rx": 95.0, "tx": 0.0, "rx0": 0.0, "tx0": 0.0}}))
    sent = alerts.check_once(isolated_database)
    assert any("已达配额" in s and "95%" in s for s in sent)
    assert alerts.check_once(isolated_database) == []
    isolated_database.store.set_metadata("traffic-daily:" + server_id, json.dumps({
        today: {"rx": 120.0, "tx": 0.0, "rx0": 0.0, "tx0": 0.0}}))
    sent = alerts.check_once(isolated_database)
    assert any("已超配额" in s for s in sent)
    # quota survives edit round-trip through billing metadata
    server = client.get("/api/servers/" + server_id).json()
    assert server["monthly_quota_gb"] == 100


def test_alert_state_survives_restart(isolated_database):
    client = admin_client()
    created = client.post("/api/servers", json={
        "name": "restart-box", "host": "203.0.113.11", "monthly_quota_gb": 100})
    server_id = created.json()["id"]
    today = date.today().isoformat()
    isolated_database.store.set_metadata("traffic-daily:" + server_id, json.dumps({
        today: {"rx": 95.0, "tx": 0.0, "rx0": 0.0, "tx0": 0.0}}))
    sent = alerts.check_once(isolated_database)
    assert any("已达配额" in s for s in sent)
    # state persisted to provider metadata
    persisted = json.loads(isolated_database.get_metadata("alert-state"))
    assert "quota90" in persisted[server_id]
    # simulate panel restart: in-memory state gone, same database
    alerts._state.clear()
    alerts._state_provider = None
    sent = alerts.check_once(isolated_database)
    assert not any("已达配额" in s for s in sent)


def test_alert_state_degrades_without_metadata():
    class BareProvider:
        def list_servers(self):
            return []

    assert alerts.check_once(BareProvider()) == []


def test_monitor_uptime_percent_from_history(isolated_database):
    provider = isolated_database
    entry = provider.create_monitor("site", "http", "https://example.com/health", 5)
    assert provider.list_monitors()[0]["uptime_percent"] is None
    for ok in (True, True, True, False):
        provider.record_monitor_result(entry["id"], ok, 10, "" if ok else "boom")
    assert provider.list_monitors()[0]["uptime_percent"] == 75.0
    # history is capped at the most recent 100 results
    for _ in range(120):
        provider.record_monitor_result(entry["id"], True, 10)
    listed = provider.list_monitors()[0]
    assert listed["uptime_percent"] == 100.0
    assert len(listed["history"]) == 100
