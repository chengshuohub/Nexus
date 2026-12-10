"""Offline / threshold / expiry alerts via a generic webhook.

Set VPS_PANEL_ALERT_WEBHOOK_URL to receive POST JSON {"text": "..."} —
compatible with Telegram bots (via a relay), WeChat Work, Slack, etc.
Checks run in a background thread; each condition alerts once until it
clears, so a flapping server does not spam.
"""

import json
import logging
import os
import threading
import time
import urllib.request
from datetime import date, datetime, timezone

logger = logging.getLogger("vps-panel.alerts")
_state = {}
_lock = threading.Lock()


_provider = None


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


def _send(text: str) -> None:
    # Always queue for pull-based delivery (e.g. Muse -> Telegram bot),
    # and also POST to a webhook when one is configured.
    if _provider is not None and hasattr(_provider, "queue_alert"):
        _provider.queue_alert(text)
    _send_email(text)
    url = os.environ.get("VPS_PANEL_ALERT_WEBHOOK_URL", "").strip()
    if not url:
        logger.warning("ALERT queued: %s", text)
        return
    try:
        request = urllib.request.Request(
            url,
            data=json.dumps({"text": text}).encode(),
            headers={"Content-Type": "application/json", "User-Agent": "VPS-Panel/1.0"},
        )
        urllib.request.urlopen(request, timeout=10).read()
    except Exception as exc:  # never let alerting break the panel
        logger.warning("alert webhook failed: %s", exc)


def check_once(provider) -> list:
    """Evaluate alert conditions; return messages sent this round."""
    cpu_limit = float(os.environ.get("VPS_PANEL_ALERT_CPU_PERCENT", "90"))
    disk_limit = float(os.environ.get("VPS_PANEL_ALERT_DISK_PERCENT", "90"))
    expiry_days = int(os.environ.get("VPS_PANEL_ALERT_EXPIRY_DAYS", "7"))
    sent = []
    with _lock:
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
            previous = _state.get(server.id, set())
            for key, message in conditions.items():
                if key not in previous:
                    _send(message)
                    sent.append(message)
            _state[server.id] = set(conditions)
    return sent


def start_alert_loop(provider, interval_seconds: int = 60) -> None:
    global _provider
    _provider = provider
    def loop():
        while True:
            try:
                check_once(provider)
            except Exception as exc:
                logger.warning("alert check failed: %s", exc)
            time.sleep(interval_seconds)

    threading.Thread(target=loop, name="alert-loop", daemon=True).start()
