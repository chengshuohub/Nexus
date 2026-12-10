"""Login audit, TOTP 2FA, read-only API tokens, history CSV export."""

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import backend.app.main as main
from backend.app.auth import _totp_at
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
    monkeypatch.delenv("VPS_PANEL_PASSWORD", raising=False)
    monkeypatch.delenv("VPS_PANEL_ADMIN_PASSWORD", raising=False)
    return provider


def login(client, username="root", password="root-pass-123", **extra):
    return client.post("/api/auth/token", data={
        "username": username, "password": password,
        "grant_type": "password", **extra})


def admin_client():
    client = TestClient(app)
    assert client.post("/api/auth/register", json={
        "username": "root", "password": "root-pass-123"}).status_code == 201
    token = login(client).json()["access_token"]
    client.headers["Authorization"] = "Bearer " + token
    return client


def test_login_audit_success_and_failure():
    client = admin_client()
    assert login(TestClient(app), password="wrong-pass-123").status_code == 401
    audit = client.get("/api/admin/audit").json()
    actions = [(e["actor"], e["action"]) for e in audit]
    assert ("root", "登录成功") in actions
    assert ("root", "登录失败") in actions


def test_totp_bind_login_and_unbind():
    client = admin_client()
    setup = client.post("/api/auth/totp/setup")
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    assert setup.json()["otpauth_uri"].startswith("otpauth://totp/")
    code = _totp_at(secret, int(time.time() // 30))
    assert client.post("/api/auth/totp/enable", json={"code": "000000"}).status_code in (200, 401)
    # enable with the real code (previous call may have consumed nothing)
    if not client.get("/api/auth/totp").json()["enabled"]:
        assert client.post("/api/auth/totp/enable", json={"code": code}).status_code == 200
    assert client.get("/api/auth/me").json()["totp_enabled"] is True
    # login without / with wrong / with right code
    plain = TestClient(app)
    missing = login(plain)
    assert missing.status_code == 401 and "totp" in missing.json()["detail"]
    wrong = login(plain, totp="000000" if code != "000000" else "111111")
    assert wrong.status_code == 401 and "totp" in wrong.json()["detail"]
    assert login(plain, totp=code).status_code == 200
    # unbind requires password
    assert client.request("DELETE", "/api/auth/totp",
                          json={"password": "nope-nope"}).status_code == 401
    assert client.request("DELETE", "/api/auth/totp",
                          json={"password": "root-pass-123"}).status_code == 200
    assert login(TestClient(app)).status_code == 200


def test_api_token_read_only():
    client = admin_client()
    created = client.post("/api/admin/api-tokens", json={"name": "ci"})
    assert created.status_code == 201
    token = created.json()["token"]
    assert token.startswith("nexus_api_")
    listed = client.get("/api/admin/api-tokens").json()
    assert listed and "token" not in listed[0] and "token_hash" not in listed[0]
    external = TestClient(app)
    external.headers["Authorization"] = "Bearer " + token
    assert external.get("/api/servers").status_code == 200
    assert external.post("/api/servers", json={
        "name": "x", "host": "203.0.113.9"}).status_code == 403
    assert external.get("/api/admin/users").status_code == 403
    assert client.delete(
        "/api/admin/api-tokens/" + created.json()["id"]).status_code == 200
    assert external.get("/api/servers").status_code == 401


def test_history_csv_export():
    client = admin_client()
    server = client.post("/api/servers", json={
        "name": "csvbox", "host": "203.0.113.55"}).json()
    response = client.get(
        "/api/servers/{}/history.csv?range=24h".format(server["id"]))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert response.text.splitlines()[0].startswith("timestamp,cpu_percent")
    assert client.get("/api/servers/nope/history.csv").status_code == 404
