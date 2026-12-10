"""Alert channel settings in the panel UI (metadata over env fallback)."""

import json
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
    for name in list(alerts._ALERT_ENV.values()):
        monkeypatch.delenv(name, raising=False)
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


def test_save_read_and_password_never_returned(isolated_database):
    client = admin_client()
    defaults = client.get("/api/admin/alert-settings").json()
    assert defaults["webhook_url"] == ""
    assert defaults["cpu_percent"] == 90
    assert defaults["has_smtp_password"] is False
    assert "smtp_password" not in defaults

    saved = client.put("/api/admin/alert-settings", json={
        "feishu_url": "https://open.feishu.cn/hook/abc",
        "smtp_host": "smtp.example.com", "smtp_port": 587,
        "smtp_user": "alerts@example.com", "smtp_password": "s3cret-pw",
        "email_to": "me@example.com",
        "cpu_percent": 80, "disk_percent": 85, "expiry_days": 14,
    })
    assert saved.status_code == 200
    body = saved.json()
    assert body["feishu_url"] == "https://open.feishu.cn/hook/abc"
    assert body["has_smtp_password"] is True
    assert "smtp_password" not in body
    assert "s3cret-pw" not in saved.text

    # stored in metadata, password included server-side only
    stored = json.loads(isolated_database.get_metadata("alert-channels"))
    assert stored["smtp_password"] == "s3cret-pw"
    assert alerts.alert_settings(isolated_database)["smtp_password"] == "s3cret-pw"

    # empty password on save = unchanged; other fields still update
    again = client.put("/api/admin/alert-settings", json={
        "smtp_password": "", "cpu_percent": 75}).json()
    assert again["cpu_percent"] == 75
    assert again["has_smtp_password"] is True
    stored = json.loads(isolated_database.get_metadata("alert-channels"))
    assert stored["smtp_password"] == "s3cret-pw"

    # audit recorded
    actions = [e["action"] for e in client.get("/api/admin/audit").json()["items"]]
    assert "修改告警设置" in actions


def test_env_fallback_and_metadata_priority(isolated_database, monkeypatch):
    monkeypatch.setenv("VPS_PANEL_ALERT_FEISHU_URL", "https://env.example/hook")
    monkeypatch.setenv("VPS_PANEL_ALERT_CPU_PERCENT", "70")
    client = admin_client()
    body = client.get("/api/admin/alert-settings").json()
    assert body["feishu_url"] == "https://env.example/hook"
    assert body["cpu_percent"] == 70
    # metadata wins once saved; explicitly clearing overrides env too
    client.put("/api/admin/alert-settings", json={"feishu_url": ""})
    body = client.get("/api/admin/alert-settings").json()
    assert body["feishu_url"] == ""
    assert body["cpu_percent"] == 70


def test_test_send_reports_each_channel(isolated_database, monkeypatch):
    client = admin_client()
    client.put("/api/admin/alert-settings", json={
        "webhook_url": "https://hooks.example.com/x",
        "feishu_url": "https://open.feishu.cn/hook/abc",
        "smtp_host": "smtp.example.com", "email_to": "me@example.com",
    })
    calls = []

    def fake_post(channel, url, payload):
        calls.append((channel, url, payload))
        return (channel != "feishu"), ("" if channel != "feishu" else "boom")

    monkeypatch.setattr(alerts, "_post_json", fake_post)
    monkeypatch.setattr(alerts, "_send_email", lambda settings, text: (True, ""))
    results = client.post("/api/admin/alert-settings/test").json()["results"]
    assert results["webhook"] == {"ok": True, "error": ""}
    assert results["feishu"] == {"ok": False, "error": "boom"}
    assert results["email"] == {"ok": True, "error": ""}
    assert "wecom" not in results and "dingtalk" not in results
    assert {c[0] for c in calls} == {"webhook", "feishu"}


def test_alert_settings_admin_only():
    client = admin_client()
    assert client.post("/api/admin/users", json={
        "username": "viewer1", "password": "viewer-pass-123"}).status_code == 201
    viewer = TestClient(app)
    token = viewer.post("/api/auth/token", data={
        "username": "viewer1", "password": "viewer-pass-123",
        "grant_type": "password"}).json()["access_token"]
    viewer.headers["Authorization"] = "Bearer " + token
    assert viewer.get("/api/admin/alert-settings").status_code == 403
    assert viewer.put("/api/admin/alert-settings", json={}).status_code == 403
    assert viewer.post("/api/admin/alert-settings/test").status_code == 403
