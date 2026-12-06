"""Minimal Linux and macOS VPS Agent.

Run on a VPS with VPS_PANEL_URL, VPS_AGENT_SERVER_ID and VPS_AGENT_TOKEN set.
The token is read from the environment and never printed.
"""

import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def _command_output(*args):
    result = subprocess.run(
        args,
        capture_output=True,
        check=True,
        text=True,
        timeout=10,
    )
    return result.stdout


def _darwin_cpu_info():
    model = "unknown"
    cores = os.cpu_count() or 1
    try:
        model = _command_output("sysctl", "-n", "machdep.cpu.brand_string").strip() or model
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        cores = int(_command_output("sysctl", "-n", "hw.ncpu").strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return model, cores


def _darwin_cpu_percent(previous):
    output = _command_output("top", "-l", "1", "-n", "0")
    match = re.search(r"CPU usage:.*?([0-9]+(?:\.[0-9]+)?)% idle", output)
    if match is None:
        raise ValueError("Unable to parse CPU usage from top")
    idle = float(match.group(1))
    return round(min(100.0, max(0.0, 100.0 - idle)), 1), previous


def _darwin_memory_gb():
    total_bytes = int(_command_output("sysctl", "-n", "hw.memsize").strip())
    vm_stat = _command_output("vm_stat")
    page_match = re.search(r"page size of ([0-9]+) bytes", vm_stat)
    if page_match is None:
        raise ValueError("Unable to determine page size from vm_stat")
    page_size = int(page_match.group(1))
    pages = {}
    for line in vm_stat.splitlines():
        key, separator, value = line.partition(":")
        number = re.search(r"[0-9]+", value)
        if separator and number:
            pages[key.strip()] = int(number.group(0))

    used_pages = sum(pages.get(key, 0) for key in (
        "Pages active",
        "Pages wired down",
        "Pages occupied by compressor",
    ))
    if used_pages:
        used_bytes = used_pages * page_size
    else:
        used_bytes = total_bytes - pages.get("Pages free", 0) * page_size
    used_bytes = min(total_bytes, max(0, used_bytes))
    return (
        round(used_bytes / 1073741824, 4),
        round(total_bytes / 1073741824, 4),
    )


def _darwin_default_interface():
    try:
        output = _command_output("route", "-n", "get", "default")
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.search(r"^\s*interface:\s*(\S+)", output, re.MULTILINE)
    return match.group(1) if match else None


def _darwin_network_bytes():
    output = _command_output("netstat", "-ibn")
    counters = {}
    for line in output.splitlines():
        fields = line.split()
        if len(fields) < 10:
            continue
        name = fields[0]
        try:
            received = int(fields[6])
            sent = int(fields[9])
        except ValueError:
            continue
        current = (received, sent)
        if name not in counters or sum(current) > sum(counters[name]):
            counters[name] = current

    interface = _darwin_default_interface()
    if interface in counters:
        return counters[interface]
    preferred = [
        (name, values) for name, values in counters.items()
        if name.startswith(("en", "eth"))
    ]
    if preferred:
        return max(preferred, key=lambda item: sum(item[1]))[1]
    fallback = [
        (name, values) for name, values in counters.items()
        if name != "lo0"
    ]
    if fallback:
        return max(fallback, key=lambda item: sum(item[1]))[1]
    return 0, 0


def _network_bytes():
    if sys.platform == "darwin":
        return _darwin_network_bytes()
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
    if sys.platform == "darwin":
        cpu, previous_cpu = _darwin_cpu_percent(previous_cpu)
        memory_used, memory_total = _darwin_memory_gb()
        cpu_model, cpu_cores = _darwin_cpu_info()
    else:
        cpu, previous_cpu = _cpu_percent(previous_cpu)
        memory_used, memory_total = _memory_gb()
        cpu_model = platform.processor() or "unknown"
        cpu_cores = os.cpu_count() or 1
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
        "cpu_model": cpu_model,
        "cpu_cores": cpu_cores,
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
