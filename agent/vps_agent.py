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
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def _network_bytes():
    received = sent = 0
    with open("/proc/net/dev", "r", encoding="utf-8") as handle:
        for line in handle:
            if ":" not in line:
                continue
            values = line.split(":", 1)[1].split()
            if len(values) >= 9:
                received += int(values[0])
                sent += int(values[8])
    return received, sent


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


def collect(previous_cpu=None, previous_network=None, elapsed=0):
    cpu, previous_cpu = _cpu_percent(previous_cpu)
    memory_used, memory_total = _memory_gb()
    disk = shutil.disk_usage("/")
    received, sent = _network_bytes()
    divisor = max(1.0, float(elapsed))
    upload = (sent - previous_network[1]) / divisor / 1048576 if previous_network else 0.0
    download = (received - previous_network[0]) / divisor / 1048576 if previous_network else 0.0
    return {
        "server_id": os.environ["VPS_AGENT_SERVER_ID"],
        "token": os.environ["VPS_AGENT_TOKEN"],
        "cpu_percent": cpu,
        "memory_used_gb": memory_used,
        "memory_total_gb": memory_total,
        "disk_used_gb": round((disk.total - disk.free) / 1073741824, 4),
        "disk_total_gb": round(disk.total / 1073741824, 4),
        "network_upload_mb_s": round(max(0.0, upload), 3),
        "network_download_mb_s": round(max(0.0, download), 3),
        "operating_system": "{} {}".format(platform.system(), platform.release()),
        "cpu_model": platform.processor() or "unknown",
        "cpu_cores": os.cpu_count() or 1,
        "agent_version": "0.1.0",
        "uptime": "unknown",
    }, previous_cpu, (received, sent)


def send(payload):
    url = os.environ["VPS_PANEL_URL"].rstrip("/") + "/api/agents/heartbeat"
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for attempt in range(2):
        try:
            with opener.open(request, timeout=30) as response:
                return response.status
        except Exception:
            if attempt == 1:
                raise
            time.sleep(2)


def main():
    interval = max(5, int(os.environ.get("VPS_AGENT_INTERVAL", "30")))
    previous_cpu = None
    previous_network = None
    previous_at = time.monotonic()
    logging.info("VPS Agent started")
    while True:
        now = time.monotonic()
        payload, previous_cpu, previous_network = collect(previous_cpu, previous_network, now - previous_at)
        previous_at = now
        try:
            send(payload)
            logging.info("Heartbeat accepted for %s", payload["server_id"])
        except Exception as error:
            logging.error("Heartbeat failed: %s", error)
        time.sleep(interval)


if __name__ == "__main__":
    main()
