"""Offline / threshold / expiry alerts via webhooks, email and pull queue.

Channels (all optional, delivered in parallel, failures only logged).
Configured in the panel UI (admin -> alert settings, stored in provider
metadata key "alert-channels"); environment variables are the fallback
when a field is not set in the panel:
- VPS_PANEL_ALERT_WEBHOOK_URL  generic POST JSON {"text": "..."}
- VPS_PANEL_ALERT_WECOM_URL    WeChat Work （企业微信） group robot
- VPS_PANEL_ALERT_DINGTALK_URL DingTalk （钉钉） group robot
- VPS_PANEL_ALERT_FEISHU_URL   Feishu/Lark （飞书） group robot
- SMTP email (VPS_PANEL_SMTP_*), plus the pull queue for relays.
Checks run in a background thread; each condition alerts once until it
clears, so a flapping server does not spam.
"""

import json
import logging
import socket
import os
import threading
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone

logger = logging.getLogger("vps-panel.alerts")
_state = {}
_lock = threading.Lock()

_provider = None
# Provider object the in-memory _state was loaded from; a different object
# (panel restart, wizard hot-switch, tests) triggers a reload so already
# alerted conditions are not re-sent after every restart.
_state_provider = None
_STATE_KEY = "alert-state"


def _serialize_state() -> str:
    return json.dumps(
        {key: sorted(values) for key, values in _state.items() if values},
        ensure_ascii=False, sort_keys=True)


def _load_state(provider) -> None:
    """Load persisted alert state from provider metadata (caller holds _lock).

    Providers without metadata methods degrade to plain in-memory state.
    """
    global _state_provider
    if _state_provider is provider:
        return
    _state.clear()
    _state_provider = provider
    if not hasattr(provider, "get_metadata"):
        return
    try:
        raw = provider.get_metadata(_STATE_KEY)
        data = json.loads(raw) if raw else {}
        if isinstance(data, dict):
            for key, values in data.items():
                if isinstance(values, (list, tuple, set)):
                    _state[str(key)] = {str(v) for v in values}
    except Exception as exc:  # corrupt state must never break alerting
        logger.warning("alert state load failed: %s", exc)
        _state.clear()


def _save_state(provider) -> None:
    """Persist alert state to provider metadata (caller holds _lock)."""
    if not hasattr(provider, "set_metadata"):
        return
    try:
        provider.set_metadata(_STATE_KEY, _serialize_state())
    except Exception as exc:
        logger.warning("alert state save failed: %s", exc)


_CHANNELS_KEY = "alert-channels"
_ALERT_STRING_FIELDS = (
    "webhook_url", "wecom_url", "dingtalk_url", "feishu_url",
    "smtp_host", "smtp_user", "smtp_password", "email_to",
)
_ALERT_ENV = {
    "webhook_url": "VPS_PANEL_ALERT_WEBHOOK_URL",
    "wecom_url": "VPS_PANEL_ALERT_WECOM_URL",
    "dingtalk_url": "VPS_PANEL_ALERT_DINGTALK_URL",
    "feishu_url": "VPS_PANEL_ALERT_FEISHU_URL",
    "smtp_host": "VPS_PANEL_SMTP_HOST",
    "smtp_port": "VPS_PANEL_SMTP_PORT",
    "smtp_user": "VPS_PANEL_SMTP_USER",
    "smtp_password": "VPS_PANEL_SMTP_PASSWORD",
    "email_to": "VPS_PANEL_ALERT_EMAIL_TO",
    "cpu_percent": "VPS_PANEL_ALERT_CPU_PERCENT",
    "disk_percent": "VPS_PANEL_ALERT_DISK_PERCENT",
    "expiry_days": "VPS_PANEL_ALERT_EXPIRY_DAYS",
}
_ALERT_DEFAULTS = {"smtp_port": 465, "cpu_percent": 90.0,
                   "disk_percent": 90.0, "expiry_days": 7}


def _stored_alert_settings(provider) -> dict:
    if provider is None or not hasattr(provider, "get_metadata"):
        return {}
    try:
        raw = provider.get_metadata(_CHANNELS_KEY)
        data = json.loads(raw) if raw else {}
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        logger.warning("alert settings load failed: %s", exc)
        return {}


def _coerce_alert_value(field, value):
    if field in _ALERT_STRING_FIELDS:
        return str(value or "").strip()
    try:
        if field in ("smtp_port", "expiry_days"):
            return int(float(value))
        return float(value)
    except (TypeError, ValueError):
        return _ALERT_DEFAULTS[field]


def alert_settings(provider=None) -> dict:
    """Effective alert config: panel metadata wins, env vars fall back.

    A field present in metadata (even an empty string, i.e. explicitly
    cleared in the UI) overrides the environment; absent fields use the
    env var, then the built-in default for numeric fields.
    """
    stored = _stored_alert_settings(provider if provider is not None else _provider)
    settings = {}
    for field, env_name in _ALERT_ENV.items():
        if field in stored and stored[field] is not None:
            settings[field] = _coerce_alert_value(field, stored[field])
        elif os.environ.get(env_name, "").strip():
            settings[field] = _coerce_alert_value(field, os.environ[env_name])
        elif field in _ALERT_DEFAULTS:
            settings[field] = _ALERT_DEFAULTS[field]
        else:
            settings[field] = ""
    return settings


def public_alert_settings(provider=None) -> dict:
    """Effective config for the API; SMTP password never leaves the server."""
    settings = alert_settings(provider)
    settings["has_smtp_password"] = bool(settings.pop("smtp_password", ""))
    return settings


def save_alert_settings(provider, updates: dict) -> dict:
    """Merge updates into metadata; empty SMTP password means unchanged."""
    stored = _stored_alert_settings(provider)
    for field, value in (updates or {}).items():
        if field not in _ALERT_ENV or value is None:
            continue
        if field == "smtp_password" and not str(value).strip():
            continue
        stored[field] = _coerce_alert_value(field, value)
    if hasattr(provider, "set_metadata"):
        provider.set_metadata(_CHANNELS_KEY, json.dumps(stored, ensure_ascii=False))
    return public_alert_settings(provider)


def _send_email(settings: dict, text: str):
    """SMTP email alert; None when not configured, else (ok, error)."""
    host = settings.get("smtp_host", "")
    to = settings.get("email_to", "")
    if not host and not to:
        return None
    if not host or not to:
        return False, "SMTP host and recipient are both required"
    try:
        import smtplib
        from email.message import EmailMessage
        msg = EmailMessage()
        msg["Subject"] = "VPS 面板告警"
        msg["From"] = settings.get("smtp_user") or "vps-panel@localhost"
        msg["To"] = to
        msg.set_content(text)
        port = int(settings.get("smtp_port") or 465)
        if port == 465:
            server = smtplib.SMTP_SSL(host, port, timeout=10)
        else:
            server = smtplib.SMTP(host, port, timeout=10)
            server.starttls()
        with server:
            user = settings.get("smtp_user", "")
            if user:
                server.login(user, settings.get("smtp_password", ""))
            server.send_message(msg)
        return True, ""
    except Exception as exc:
        logger.warning("alert email failed: %s", exc)
        return False, str(exc)[:200]


def _post_json(channel: str, url: str, payload: dict):
    """POST JSON; returns (ok, error), never raises."""
    try:
        request = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode(),
            headers={"Content-Type": "application/json", "User-Agent": "Nexus/1.0"},
        )
        urllib.request.urlopen(request, timeout=10).read()
        return True, ""
    except Exception as exc:  # never let alerting break the panel
        logger.warning("alert %s failed: %s", channel, exc)
        return False, str(exc)[:200]


def _bot_channels(settings: dict, text: str) -> list:
    return [
        ("wecom", settings.get("wecom_url", ""),
         {"msgtype": "text", "text": {"content": text}}),
        ("dingtalk", settings.get("dingtalk_url", ""),
         {"msgtype": "text", "text": {"content": text}}),
        ("feishu", settings.get("feishu_url", ""),
         {"msg_type": "text", "content": {"text": text}}),
    ]


def send_test_alert(provider=None, text: str = "✅ Nexus 告警测试：通道已接通") -> dict:
    """Send a test message to every configured channel.

    Returns {channel: {"ok": bool, "error": str}} for configured
    channels only (webhook / wecom / dingtalk / feishu / email).
    """
    settings = alert_settings(provider)
    results = {}
    if settings.get("webhook_url"):
        ok, error = _post_json("webhook", settings["webhook_url"], {"text": text})
        results["webhook"] = {"ok": ok, "error": error}
    for channel, url, payload in _bot_channels(settings, text):
        if url:
            ok, error = _post_json(channel, url, payload)
            results[channel] = {"ok": ok, "error": error}
    email = _send_email(settings, text)
    if email is not None:
        results["email"] = {"ok": email[0], "error": email[1]}
    return results


def _send(text: str) -> None:
    # Always queue for pull-based delivery (e.g. Muse -> Telegram bot),
    # and fan out to every configured channel in parallel.
    if _provider is not None and hasattr(_provider, "queue_alert"):
        _provider.queue_alert(text)
    settings = alert_settings(_provider)
    delivered = _send_email(settings, text) is not None
    for channel, url, payload in _bot_channels(settings, text):
        if url:
            _post_json(channel, url, payload)
            delivered = True
    if settings.get("webhook_url"):
        _post_json("webhook", settings["webhook_url"], {"text": text})
        delivered = True
    if not delivered:
        logger.warning("ALERT queued: %s", text)


def probe_monitor(monitor: dict, timeout: float = 5.0):
    """Probe one monitor; returns (ok, latency_ms, error)."""
    target = str(monitor.get("target") or "").strip()
    started = time.monotonic()
    try:
        if monitor.get("type") == "tcp":
            if target.startswith("["):
                host, _, rest = target[1:].partition("]")
                port = int(rest.lstrip(":"))
            else:
                host, _, port_text = target.rpartition(":")
                port = int(port_text)
            with socket.create_connection((host, port), timeout=timeout):
                pass
        else:
            request = urllib.request.Request(
                target, headers={"User-Agent": "Nexus-Monitor/1.0"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = response.getcode() or 200
                response.read(1024)
            if status >= 400:
                return False, (time.monotonic() - started) * 1000, "HTTP {}".format(status)
        return True, (time.monotonic() - started) * 1000, ""
    except urllib.error.HTTPError as exc:
        return False, (time.monotonic() - started) * 1000, "HTTP {}".format(exc.code)
    except Exception as exc:
        return False, (time.monotonic() - started) * 1000, str(exc)[:200]


def _monitor_due(monitor: dict, now: datetime) -> bool:
    last = monitor.get("last_checked_at") or ""
    if not last:
        return True
    try:
        checked = datetime.fromisoformat(last)
        if checked.tzinfo is None:
            checked = checked.replace(tzinfo=timezone.utc)
    except ValueError:
        return True
    interval = timedelta(minutes=int(monitor.get("interval_minutes") or 5))
    return now - checked >= interval - timedelta(seconds=5)


def _check_monitors(provider, now: datetime) -> list:
    """Probe due monitors; alert once on failure, once on recovery."""
    sent = []
    if not hasattr(provider, "list_monitors"):
        return sent
    for monitor in provider.list_monitors():
        if not _monitor_due(monitor, now):
            continue
        ok, latency, error = probe_monitor(monitor)
        provider.record_monitor_result(monitor["id"], ok, latency, error)
        key = "monitor:" + monitor["id"]
        was_down = key in _state.get("__monitors__", set())
        if not ok and not was_down:
            message = "🔴 服务探活失败：{}（{}）{}".format(
                monitor["name"], monitor["target"], error)
            _send(message)
            sent.append(message)
        elif ok and was_down:
            message = "✅ 服务已恢复：{}（{}）延迟 {:.0f}ms".format(
                monitor["name"], monitor["target"], latency)
            _send(message)
            sent.append(message)
        down = set(_state.get("__monitors__", set()))
        if ok:
            down.discard(key)
        else:
            down.add(key)
        _state["__monitors__"] = down
    return sent


def _check_ping_checks(provider) -> list:
    """Alert once when a dead-man's-switch check goes overdue."""
    sent = []
    if not hasattr(provider, "list_ping_checks"):
        return sent
    overdue = set()
    for check in provider.list_ping_checks():
        key = "ping:" + check["id"]
        if check.get("status") == "overdue":
            overdue.add(key)
            if key not in _state.get("__ping_checks__", set()):
                message = "🔴 心跳监测超时：{} 超过 {} 分钟未 ping（最后：{}）".format(
                    check["name"], check["period_minutes"],
                    check.get("last_ping_at") or "从未")
                _send(message)
                sent.append(message)
        elif key in _state.get("__ping_checks__", set()):
            message = "✅ 心跳监测恢复：{}".format(check["name"])
            _send(message)
            sent.append(message)
    _state["__ping_checks__"] = overdue
    return sent


def check_once(provider) -> list:
    """Evaluate alert conditions; return messages sent this round."""
    global _provider
    _provider = provider
    settings = alert_settings(provider)
    cpu_limit = float(settings["cpu_percent"])
    disk_limit = float(settings["disk_percent"])
    expiry_days = int(settings["expiry_days"])
    sent = []
    with _lock:
        _load_state(provider)
        before = _serialize_state()
        for server in provider.list_servers():
            conditions = {}
            if server.status == "offline":
                conditions["offline"] = f"🔴 {server.name}（{server.host}）已离线"
            if server.status == "online" and server.metrics.cpu_percent >= cpu_limit:
                conditions["cpu"] = (
                    f"⚠️ {server.name} CPU {server.metrics.cpu_percent:.0f}% "
                    f"超过阈值 {cpu_limit:.0f}%")
            if server.metrics.disk_total_gb > 0:
                disk_pct = server.metrics.disk_used_gb / server.metrics.disk_total_gb * 100
                if disk_pct >= disk_limit:
                    conditions["disk"] = f"⚠️ {server.name} 磁盘 {disk_pct:.0f}% 超过阈值 {disk_limit:.0f}%"
            if server.expires_at:
                try:
                    days_left = (date.fromisoformat(server.expires_at) - date.today()).days
                    if days_left <= expiry_days:
                        conditions["expiry"] = (
                            f"⏰ {server.name} 将于 {server.expires_at} 到期"
                            f"（剩 {days_left} 天）{server.price}")
                except ValueError:
                    pass
            quota = float(getattr(server, "monthly_quota_gb", 0) or 0)
            if quota > 0 and hasattr(provider, "monthly_traffic"):
                try:
                    months = provider.monthly_traffic(server.id) or []
                    current = next(
                        (m for m in months if m["month"] == date.today().strftime("%Y-%m")),
                        None)
                    if current:
                        used = current["download_gb"] + current["upload_gb"]
                        pct = used / quota * 100
                        if pct >= 100:
                            conditions["quota100"] = (
                                f"🔴 {server.name} 本月流量 {used:.1f}GB 已超配额 "
                                f"{quota:.0f}GB（{pct:.0f}%）")
                        elif pct >= 90:
                            conditions["quota90"] = (
                                f"⚠️ {server.name} 本月流量 {used:.1f}GB 已达配额 "
                                f"{quota:.0f}GB 的 {pct:.0f}%")
                except Exception:
                    pass
            previous = _state.get(server.id, set())
            for key, message in conditions.items():
                if key not in previous:
                    _send(message)
                    sent.append(message)
            _state[server.id] = set(conditions)
        now = datetime.now(timezone.utc)
        sent.extend(_check_monitors(provider, now))
        sent.extend(_check_ping_checks(provider))
        if _serialize_state() != before:
            _save_state(provider)
    return sent


def start_alert_loop(provider, interval_seconds: int = 60) -> None:
    global _provider
    _provider = provider
    with _lock:
        _load_state(provider)
    def loop():
        while True:
            try:
                check_once(provider)
            except Exception as exc:
                logger.warning("alert check failed: %s", exc)
            time.sleep(interval_seconds)

    threading.Thread(target=loop, name="alert-loop", daemon=True).start()
