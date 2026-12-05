"""In-memory sample VPS data. This provider makes no network connections."""

from datetime import datetime, timedelta, timezone
from typing import List, Optional

from backend.app.providers.base import VpsProvider
from backend.app.providers.history import generate_history
from backend.app.schemas import HistoryResponse, Metrics, Server


class MockVpsProvider(VpsProvider):
    """Return a small, deterministic inventory for UI development."""

    def __init__(self) -> None:
        collected_at = datetime.now(timezone.utc)
        self._history_anchor_epoch = collected_at.timestamp()
        created_at = collected_at - timedelta(days=90)
        self._servers = [
            Server(
                id="vps-sg-01",
                name="edge-sg-01",
                host="203.0.113.10",
                region="Singapore",
                provider="Example Cloud",
                operating_system="Ubuntu 24.04 LTS",
                cpu_model="AMD EPYC 7B12",
                cpu_cores=4,
                created_at=created_at,
                updated_at=collected_at,
                status="online",
                uptime="18d 6h",
                tags=["production", "edge"],
                metrics=Metrics(cpu_percent=23.4, memory_used_gb=3.2, memory_total_gb=8.0,
                                disk_used_gb=42.1, disk_total_gb=100.0,
                                network_upload_mb_s=2.4, network_download_mb_s=14.8,
                                collected_at=collected_at),
            ),
            Server(
                id="vps-jp-01",
                name="worker-tokyo-01",
                host="198.51.100.24",
                region="Tokyo",
                provider="Example Compute",
                operating_system="Debian 12",
                cpu_model="Intel Xeon Gold 6248R",
                cpu_cores=8,
                created_at=created_at - timedelta(days=30),
                updated_at=collected_at,
                status="online",
                uptime="7d 2h",
                tags=["worker", "staging"],
                metrics=Metrics(cpu_percent=48.7, memory_used_gb=5.6, memory_total_gb=16.0,
                                disk_used_gb=118.0, disk_total_gb=250.0,
                                network_upload_mb_s=5.7, network_download_mb_s=22.3,
                                collected_at=collected_at),
            ),
            Server(
                id="vps-us-01",
                name="backup-west-01",
                host="192.0.2.55",
                region="US West",
                provider="Example Cloud",
                operating_system="Ubuntu 22.04 LTS",
                cpu_model="Intel Xeon E-2388G",
                cpu_cores=2,
                created_at=created_at - timedelta(days=60),
                updated_at=collected_at,
                status="offline",
                uptime="—",
                tags=["backup"],
                metrics=Metrics(cpu_percent=0.0, memory_used_gb=0.0, memory_total_gb=4.0,
                                disk_used_gb=21.4, disk_total_gb=80.0,
                                network_upload_mb_s=0.0, network_download_mb_s=0.0,
                                collected_at=collected_at),
            ),
        ]

    def list_servers(self) -> List[Server]:
        return list(self._servers)

    def get_server(self, server_id: str) -> Optional[Server]:
        return next((server for server in self._servers if server.id == server_id), None)

    def get_history(self, server_id: str, range_key: str) -> Optional[HistoryResponse]:
        if self.get_server(server_id) is None:
            return None
        return generate_history(server_id, range_key, self._history_anchor_epoch)
