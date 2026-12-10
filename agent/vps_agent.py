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
import socket

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

AGENT_VERSION = "0.3.0"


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


def _linux_default_interface():
    try:
        with open("/proc/net/route", "r", encoding="utf-8") as handle:
            next(handle)
            for line in handle:
                fields = line.split()
                if len(fields) >= 2 and fields[1] == "00000000":
                    return fields[0]
    except (OSError, StopIteration):
        pass
    return None


def _network_bytes():
    if sys.platform == "darwin":
        return _darwin_network_bytes()
    counters = {}
    with open("/proc/net/dev", "r", encoding="utf-8") as handle:
        for line in handle:
            if ":" not in line:
                continue
            name, _, rest = line.partition(":")
            values = rest.split()
            if len(values) >= 9:
                counters[name.strip()] = (int(values[0]), int(values[8]))
    # Prefer the default-route interface; summing every interface double
    # counts loopback, Docker bridges and veth pairs.
    interface = _linux_default_interface()
    if interface in counters:
        return counters[interface]
    excluded = ("lo", "docker", "veth", "br-", "virbr")
    received = sent = 0
    for name, (rx, tx) in counters.items():
        if name.startswith(excluded):
            continue
        received += rx
        sent += tx
    return received, sent


def _linux_cpu_model():
    try:
        with open("/proc/cpuinfo", "r", encoding="utf-8") as handle:
            for line in handle:
                key, separator, value = line.partition(":")
                if separator and key.strip() in ("model name", "Hardware") and value.strip():
                    return value.strip()[:160]
    except OSError:
        pass
    return platform.machine() or "unknown"


def _format_uptime(seconds):
    seconds = int(seconds)
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes = remainder // 60
    if days:
        return "{}d {}h".format(days, hours)
    if hours:
        return "{}h {}m".format(hours, minutes)
    return "{}m".format(minutes)


def _uptime():
    try:
        if sys.platform == "darwin":
            output = _command_output("sysctl", "-n", "kern.boottime")
            match = re.search(r"sec\s*=\s*(\d+)", output)
            if match:
                return _format_uptime(time.time() - int(match.group(1)))
        else:
            with open("/proc/uptime", "r", encoding="utf-8") as handle:
                return _format_uptime(float(handle.read().split()[0]))
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        pass
    return "unknown"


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


def _extra_info(received, sent):
    info = {
        "hostname": socket.gethostname(),
        "arch": platform.machine(),
        "kernel": platform.release(),
        "python": platform.python_version(),
        "network_rx_gb": round(received / 1073741824, 3),
        "network_tx_gb": round(sent / 1073741824, 3),
    }
    try:
        load1, load5, load15 = os.getloadavg()
        info.update({"load1": round(load1, 2), "load5": round(load5, 2),
                     "load15": round(load15, 2)})
    except (OSError, AttributeError):
        pass
    try:
        info["processes"] = sum(1 for name in os.listdir("/proc") if name.isdigit())
    except OSError:
        try:
            import subprocess
            out = subprocess.run(["ps", "-axo", "pid="], capture_output=True, text=True, timeout=5)
            info["processes"] = len([l for l in out.stdout.splitlines() if l.strip()])
        except Exception:
            pass
    if platform.system() == "Darwin":
        try:
            import re, subprocess
            out = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, timeout=5).stdout
            m = re.search(r"total = ([\d.]+)M.*used = ([\d.]+)M", out)
            if m:
                info["swap_total_gb"] = round(float(m.group(1)) / 1024, 3)
                info["swap_used_gb"] = round(float(m.group(2)) / 1024, 3)
            vm = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=5).stdout
            page = 4096
            pm = re.search(r"page size of (\d+) bytes", vm)
            if pm:
                page = int(pm.group(1))
            def pages(name):
                mm = re.search(name + r":\s+(\d+)", vm)
                return int(mm.group(1)) * page / 1073741824 if mm else 0
            info["memory_available_gb"] = round(pages("Pages free") + pages("Pages inactive"), 3)
            info["memory_cached_gb"] = round(pages("Pages inactive"), 3)
        except Exception:
            pass
    try:
        values = {}
        with open("/proc/meminfo", encoding="utf-8") as handle:
            for line in handle:
                key, value = line.split(":", 1)
                values[key] = int(value.strip().split()[0])
        info["swap_total_gb"] = round(values.get("SwapTotal", 0) / 1048576, 3)
        info["swap_used_gb"] = round(
            (values.get("SwapTotal", 0) - values.get("SwapFree", 0)) / 1048576, 3)
        info["memory_available_gb"] = round(values.get("MemAvailable", 0) / 1048576, 3)
        info["memory_cached_gb"] = round(values.get("Cached", 0) / 1048576, 3)
    except (OSError, ValueError, IndexError):
        pass
    try:
        with open("/proc/uptime", encoding="utf-8") as handle:
            info["uptime_seconds"] = int(float(handle.read().split()[0]))
    except (OSError, ValueError, IndexError):
        pass
    try:
        interfaces = []
        with open("/proc/net/dev", encoding="utf-8") as handle:
            for line in handle.readlines()[2:]:
                name = line.split(":", 1)[0].strip()
                if name and name != "lo":
                    interfaces.append(name)
        info["interfaces"] = interfaces[:12]
    except OSError:
        pass
    if not info.get("interfaces") and sys.platform == "darwin":
        try:
            out = subprocess.check_output(["ifconfig", "-l"], text=True, timeout=3)
            info["interfaces"] = [n for n in out.split() if n != "lo0"][:12]
        except Exception:
            pass
    return info


def collect(previous_cpu=None, previous_network=None, elapsed=0):
    if sys.platform == "darwin":
        cpu, previous_cpu = _darwin_cpu_percent(previous_cpu)
        memory_used, memory_total = _darwin_memory_gb()
        cpu_model, cpu_cores = _darwin_cpu_info()
    else:
        cpu, previous_cpu = _cpu_percent(previous_cpu)
        memory_used, memory_total = _memory_gb()
        cpu_model = _linux_cpu_model()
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
        "agent_version": AGENT_VERSION,
        "info": _extra_info(received, sent),
        "uptime": _uptime(),
    }, previous_cpu, (received, sent)


def send(payload):
    url = os.environ["VPS_PANEL_URL"].rstrip("/") + "/api/agents/heartbeat"
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", "User-Agent": "VPS-Agent/0.3"}
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for attempt in range(2):
        try:
            with opener.open(request, timeout=30) as response:
                body = response.read()
                try:
                    reply = json.loads(body)
                    latest = reply.get("agent_latest_version", "")
                    force_update = bool(reply.get("force_update"))
                except ValueError:
                    latest = ""
                    force_update = False
                if force_update or (latest and latest != AGENT_VERSION):
                    _self_update(opener, latest or AGENT_VERSION)
                return response.status
        except Exception:
            if attempt == 1:
                raise
            time.sleep(2)


def _self_update(opener, latest):
    """Download the newer Agent from the panel and restart into it."""
    if os.environ.get("VPS_AGENT_NO_UPDATE"):
        return
    url = os.environ["VPS_PANEL_URL"].rstrip("/") + "/agent/vps_agent.py"
    request = urllib.request.Request(url, headers={"User-Agent": "VPS-Agent/" + AGENT_VERSION})
    with opener.open(request, timeout=30) as response:
        code = response.read()
    if b"AGENT_VERSION" not in code or len(code) < 1000:
        logging.warning("Agent update download looks invalid; skipping")
        return
    path = os.path.abspath(__file__)
    with open(path + ".new", "wb") as handle:
        handle.write(code)
    os.replace(path + ".new", path)
    logging.info("Agent updated to %s; restarting", latest)
    os.execv(sys.executable, [sys.executable, path])


def main():
    missing = [name for name in ("VPS_PANEL_URL", "VPS_AGENT_SERVER_ID", "VPS_AGENT_TOKEN")
               if not os.environ.get(name)]
    if missing:
        logging.error("Missing required environment variables: %s", ", ".join(missing))
        return 2
    panel_url = os.environ["VPS_PANEL_URL"]
    if panel_url.startswith("http://") and not any(
        host in panel_url for host in ("127.0.0.1", "localhost", "[::1]")
    ):
        logging.warning(
            "VPS_PANEL_URL uses plain HTTP: the Agent token travels unencrypted. "
            "Use HTTPS or a private network (e.g. Tailscale) in production."
        )
    interval = max(5, int(os.environ.get("VPS_AGENT_INTERVAL", "30")))
    previous_cpu = None
    previous_network = None
    previous_at = time.monotonic()
    logging.info("VPS Agent started")
    while True:
        now = time.monotonic()
        try:
            payload, previous_cpu, previous_network = collect(
                previous_cpu, previous_network, now - previous_at
            )
            previous_at = now
            send(payload)
            logging.info("Heartbeat accepted for %s", payload["server_id"])
        except Exception as error:
            # A transient collection or network failure must not kill the Agent.
            logging.error("Heartbeat failed: %s", error)
        time.sleep(interval)
    return 0


if __name__ == "__main__":
    sys.exit(main())
