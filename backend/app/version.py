"""Panel version + daily GitHub update check (failures are silent)."""

import json
import logging
import os
import re
import threading
import time
import urllib.request
from pathlib import Path

logger = logging.getLogger("nexus.version")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_VERSION = "1.0.0"
REPO = os.environ.get("VPS_PANEL_GITHUB_REPO", "chengshuohub/Nexus").strip() or "chengshuohub/Nexus"
CHECK_INTERVAL_SECONDS = 24 * 60 * 60

_lock = threading.Lock()
_cache = {"latest": None, "url": None, "checked_at": 0.0}
_loop_started = False


def current_version() -> str:
    try:
        value = (PROJECT_ROOT / "VERSION").read_text(encoding="utf-8").strip()
        return value.lstrip("v") or DEFAULT_VERSION
    except OSError:
        return DEFAULT_VERSION


def _parse(version):
    if not version:
        return ()
    parts = re.findall(r"\d+", str(version).lstrip("v").split("-")[0])
    return tuple(int(p) for p in parts[:4])


def is_newer(latest, current=None) -> bool:
    latest_t, current_t = _parse(latest), _parse(current or current_version())
    if not latest_t or not current_t:
        return False
    width = max(len(latest_t), len(current_t))
    return latest_t + (0,) * (width - len(latest_t)) > current_t + (0,) * (width - len(current_t))


def _fetch_json(url):
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "Nexus/" + current_version()},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def check_latest() -> dict:
    """Query GitHub releases, then tags. Never raises."""
    latest = url = None
    try:
        data = _fetch_json(f"https://api.github.com/repos/{REPO}/releases/latest")
        latest = str(data.get("tag_name") or "").lstrip("v") or None
        url = data.get("html_url")
    except Exception:
        try:
            data = _fetch_json(f"https://api.github.com/repos/{REPO}/tags?per_page=1")
            if data:
                latest = str(data[0].get("name") or "").lstrip("v") or None
                url = f"https://github.com/{REPO}/releases/tag/{data[0].get('name')}"
        except Exception as exc:
            logger.debug("version check failed: %s", exc)
    with _lock:
        _cache.update({"latest": latest, "url": url, "checked_at": time.time()})
    return version_info()


def version_info() -> dict:
    with _lock:
        latest, url = _cache["latest"], _cache["url"]
    current = current_version()
    return {
        "version": current,
        "latest_version": latest,
        "update_available": bool(latest and is_newer(latest, current)),
        "release_url": url or f"https://github.com/{REPO}/releases",
    }


def start_version_loop() -> None:
    global _loop_started
    if _loop_started or os.environ.get("VPS_PANEL_VERSION_CHECK", "1").strip() == "0":
        return
    _loop_started = True

    def loop():
        while True:
            check_latest()
            time.sleep(CHECK_INTERVAL_SECONDS)

    threading.Thread(target=loop, name="version-check", daemon=True).start()
