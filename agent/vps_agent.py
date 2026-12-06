"""Minimal Linux VPS Agent.

Run on a VPS with VPS_PANEL_URL, VPS_AGENT_SERVER_ID and VPS_AGENT_TOKEN set.
The token is read from the environment and never printed.
"""

import json
import os
import platform
import shutil
import time
import urllib.request


def _cpu_percent(previous):
    with open("/proc/stat", "r", encoding="utf-8") as handle:
        values = list(map(int, handle.readline().split()[1:]))
    idle = values[3] + (values[4] if len(values) > 4 else 0)
    total = sum(values)
    if previous is None:
        return 0.0, (total, idle)
    old_total, old_idle = previous
    total_delta = max(1, total - old_total)
    return round((1 - (idle - old_idle) / total_delta) * 100, 1), (total, idle)


def _memory_gb():
    values = {}
    with open("/proc/meminfo", "r", encoding="utf-8") as handle:
        for line in handle:
            key, value = line.split(":", 1)
            values[key] = int(value.strip().split()[0])
    total = values["MemTotal"] / 1048576
    available = values.get("MemAvailable", values["MemFree"]) / 1048576
    return round(total - available, 4), round(total, 4)


def collect(previous_cpu=None):
    cpu, previous_cpu = _cpu_percent(previous_cpu)
    memory_used, memory_total = _memory_gb()
    disk = shutil.disk_usage("/")
    return {
        "server_id": os.environ["VPS_AGENT_SERVER_ID"],
        "token": os.environ["VPS_AGENT_TOKEN"],
        "cpu_percent": cpu,
        "memory_used_gb": memory_used,
        "memory_total_gb": memory_total,
        "disk_used_gb": round((disk.total - disk.free) / 1073741824, 4),
        "disk_total_gb": round(disk.total / 1073741824, 4),
        "network_upload_mb_s": 0.0,
        "network_download_mb_s": 0.0,
        "operating_system": "{} {}".format(platform.system(), platform.release()),
        "cpu_model": platform.processor() or "unknown",
        "cpu_cores": os.cpu_count() or 1,
        "agent_version": "0.1.0",
        "uptime": "unknown",
    }, previous_cpu


def send(payload):
    url = os.environ["VPS_PANEL_URL"].rstrip("/") + "/api/agents/heartbeat"
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return response.status


def main():
    interval = max(5, int(os.environ.get("VPS_AGENT_INTERVAL", "30")))
    previous_cpu = None
    while True:
        payload, previous_cpu = collect(previous_cpu)
        send(payload)
        time.sleep(interval)


if __name__ == "__main__":
    main()
