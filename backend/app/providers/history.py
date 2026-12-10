"""Deterministic mock history shared by in-memory seeds and SQLite data."""

import math
from datetime import datetime, timezone
from typing import Literal, Optional

from backend.app.schemas import HistoryPoint, HistoryResponse

HistoryRange = Literal["1h", "6h", "24h", "7d"]
HISTORY_RANGES = {
    "1h": (60, 61),
    "6h": (300, 73),
    "24h": (900, 97),
    "7d": (3600, 169),
}


def generate_history(
    server_id: str,
    range_key: str,
    anchor_epoch: float,
) -> Optional[HistoryResponse]:
    """Generate ordered, repeatable data points for a server and range."""
    range_config = HISTORY_RANGES.get(range_key)
    if range_config is None:
        return None

    step_seconds, point_count = range_config
    end_epoch = math.floor(anchor_epoch / step_seconds) * step_seconds
    seed = sum((index + 1) * ord(char) for index, char in enumerate(server_id))
    points = []

    for index in range(point_count):
        point_epoch = end_epoch - (point_count - 1 - index) * step_seconds
        phase = point_epoch / step_seconds * 0.19 + seed
        cpu = 38.0 + 25.0 * math.sin(phase)
        memory = 52.0 + 9.0 * math.sin(phase * 0.31 + 1.2)
        disk = min(95.0, max(0.0, 40.0 + index * 0.045 + (seed % 17)))
        upload = max(0.2, 4.0 + 2.6 * math.sin(phase * 0.73 + 0.4))
        download = max(0.4, 15.0 + 8.0 * math.sin(phase * 0.57 + 2.0))
        points.append(HistoryPoint(
            timestamp=datetime.fromtimestamp(point_epoch, timezone.utc),
            cpu_percent=round(cpu, 1),
            memory_percent=round(memory, 1),
            disk_percent=round(disk, 1),
            network_upload_mb_s=round(upload, 2),
            network_download_mb_s=round(download, 2),
        ))

    return HistoryResponse(server_id=server_id, range=range_key, points=points, source="simulated")
