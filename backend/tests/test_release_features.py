"""One-line install assets, version check, demo mode, bot alert channels."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import backend.app.alerts as alerts
import backend.app.main as main
import backend.app.version as version_mod
from backend.app.db import ServerDatabase
from backend.app.main import app
from backend.app.providers.sqlite import SQLiteVpsProvider

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    provider = SQLiteVpsProvider(ServerDatabase(tmp_path / "servers.sqlite3"))
    provider.initialize()
    monkeypatch.setattr(main, "provider", provider)
    main._login_limiter._hits.clear()
    for name in ("VPS_PANEL_PASSWORD", "VPS_PANEL_ADMIN_PASSWORD", "VPS_PANEL_DEMO"):
        monkeypatch.delenv(name, raising=False)
    return provider


def test_install_script_and_version_file():
    script = (ROOT / "install.sh").read_text(encoding="utf-8")
    assert "chengshuohub/Nexus.git" in script
    assert "python3 -m venv" in script and "systemctl" in script
    assert (ROOT / "VERSION").read_text(encoding="utf-8").strip() == "1.0.0"


def test_version_compare_and_endpoint(isolated, monkeypatch):
    assert version_mod.is_newer("1.1.0", "1.0.0")
    assert version_mod.is_newer("v2.0", "1.9.9")
    assert not version_mod.is_newer("1.0.0", "1.0.0")
    assert not version_mod.is_newer(None, "1.0.0")
    monkeypatch.setitem(version_mod._cache, "latest", "9.9.9")
    monkeypatch.setitem(version_mod._cache, "url", "https://example.invalid/r")
    body = TestClient(app).get("/api/version").json()
    assert body["version"] == "1.0.0"
    assert body["latest_version"] == "9.9.9" and body["update_available"] is True


def test_version_check_failure_is_silent(monkeypatch):
    def boom(url):
        raise OSError("offline")

    monkeypatch.setattr(version_mod, "_fetch_json", boom)
    info = version_mod.check_latest()
    assert info["version"] == "1.0.0" and info["update_available"] is False


def test_demo_mode_seeds_viewer_and_servers(isolated, monkeypatch):
    assert isolated.seed_demo_mode() is False  # off by default
    monkeypatch.setenv("VPS_PANEL_DEMO", "1")
    assert isolated.seed_demo_mode() is True
    assert isolated.seed_demo_mode() is True  # idempotent
    user = isolated.authenticate_user("demo", "demo1234")
    assert user is not None and user["role"] == "viewer"
    servers = isolated.list_servers()
    assert len(servers) == 3
    history = isolated.get_history(servers[0].id, "24h")
    assert history.source == "simulated" and history.points
    status = TestClient(app).get("/api/auth/status").json()
    assert status["demo"] is True and status["needs_setup"] is False


def test_bot_alert_channels_payloads(monkeypatch):
    sent = {}

    class FakeResponse:
        def read(self):
            return b"{}"

    def fake_urlopen(request, timeout=0):
        sent[request.full_url] = json.loads(request.data.decode())
        return FakeResponse()

    monkeypatch.setattr(alerts.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("VPS_PANEL_ALERT_WECOM_URL", "https://wecom.invalid/hook")
    monkeypatch.setenv("VPS_PANEL_ALERT_DINGTALK_URL", "https://ding.invalid/hook")
    monkeypatch.setenv("VPS_PANEL_ALERT_FEISHU_URL", "https://feishu.invalid/hook")
    monkeypatch.setenv("VPS_PANEL_ALERT_WEBHOOK_URL", "https://generic.invalid/hook")
    monkeypatch.delenv("VPS_PANEL_SMTP_HOST", raising=False)
    monkeypatch.setattr(alerts, "_provider", None)
    alerts._send("🔴 test 已离线")
    assert sent["https://wecom.invalid/hook"] == {
        "msgtype": "text", "text": {"content": "🔴 test 已离线"}}
    assert sent["https://ding.invalid/hook"] == {
        "msgtype": "text", "text": {"content": "🔴 test 已离线"}}
    assert sent["https://feishu.invalid/hook"] == {
        "msg_type": "text", "content": {"text": "🔴 test 已离线"}}
    assert sent["https://generic.invalid/hook"] == {"text": "🔴 test 已离线"}
