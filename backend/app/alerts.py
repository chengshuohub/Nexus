"""Offline / threshold / expiry alerts via webhooks, email and pull queue.

Channels (all optional, delivered in parallel, failures only logged):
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


def _send_email(text: str) -> None:
    """Optional SMTP email alert: set VPS_PANEL_SMTP_HOST/USER/PASSWORD/TO."""
    host = os.environ.get("VPS_PANEL_SMTP_HOST", "").strip()
    to = os.environ.get("VPS_PANEL_ALERT_EMAIL_TO", "").strip()
    if not host or not to:
        return
    try:
        import smtplib
        from email.message import EmailMessage
        msg = EmailMessage()
        msg["Subject"] = "VPS 面板告警"
        msg["From"] = os.environ.get("VPS_PANEL_SMTP_USER", "vps-panel@localhost")
        msg["To"] = to
        msg.set_content(text)
        port = int(os.environ.get("VPS_PANEL_SMTP_PORT", "465"))
        if port == 465:
            server = smtplib.SMTP_SSL(host, port, timeout=10)
        else:
            server = smtplib.SMTP(host, port, timeout=10)
            server.starttls()
        with server:
            user = os.environ.get("VPS_PANEL_SMTP_USER", "")
            password = os.environ.get("VPS_PANEL_SMTP_PASSWORD", "")
            if user:
                server.login(user, password)
            server.send_message(msg)
    except Exception as exc:
        logger.warning("alert email failed: %s", exc)


def _post_json(channel: str, url: str, payload: dict) -> None:
    try:
        request = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode(),
            headers={"Content-Type": "application/json", "User-Agent": "Nexus/1.0"},
        )
        urllib.request.urlopen(request, timeout=10).read()
    except Exception as exc:  # never let alerting break the panel
        logger.warning("alert %s failed: %s", channel, exc)


def _send_bots(text: str) -> bool:
    """WeCom / DingTalk / Feishu group robots; True if any configured."""
    channels = [
        ("wecom", "VPS_PANEL_ALERT_WECOM_URL",
         {"msgtype": "text", "text": {"content": text}}),
        ("dingtalk", "VPS_PANEL_ALERT_DINGTALK_URL",
         {"msgtype": "text", "text": {"content": text}}),
        ("feishu", "VPS_PANEL_ALERT_FEISHU_URL",
         {"msg_type": "text", "content": {"text": text}}),
    ]
    sent = False
    for channel, env_name, payload in channels:
        url = os.environ.get(env_name, "").strip()
        if url:
            _post_json(channel, url, payload)
            sent = True
    return sent


def _send(text: str) -> None:
    # Always queue for pull-based delivery (e.g. Muse -> Telegram bot),
    # and fan out to every configured channel in parallel.
    if _provider is not None and hasattr(_provider, "queue_alert"):
        _provider.queue_alert(text)
    _send_email(text)
    delivered = _send_bots(text)
    url = os.environ.get("VPS_PANEL_ALERT_WEBHOOK_URL", "").strip()
    if url:
        _post_json("webhook", url, {"text": text})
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
    cpu_limit = float(os.environ.get("VPS_PANEL_ALERT_CPU_PERCENT", "90"))
    disk_limit = float(os.environ.get("VPS_PANEL_ALERT_DISK_PERCENT", "90"))
    expiry_days = int(os.environ.get("VPS_PANEL_ALERT_EXPIRY_DAYS", "7"))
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
