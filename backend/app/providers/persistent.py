"""Shared application behavior for persistent VPS data providers."""

import time
import unicodedata
import uuid
import hashlib
import json
import secrets
import ipaddress
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import List, Optional

from backend.app.db import DuplicateServerError
from backend.app.providers.base import ServerStore, StoredMonitoringSample, VpsProvider
from backend.app.providers.history import HISTORY_RANGES, generate_history
from backend.app.providers.mock import MockVpsProvider
from backend.app.schemas import HistoryPoint, HistoryResponse, Metrics, Server, ServerInput


class PersistentVpsProvider(VpsProvider):
    """Apply identical IDs, normalization, history mapping, and CRUD semantics."""

    def __init__(
        self,
        store: ServerStore,
        seed_provider: Optional[MockVpsProvider] = None,
    ) -> None:
        self.store = store
        self.seed_provider = seed_provider or MockVpsProvider()
        self._seed_enabled = seed_provider is not None
        self._initialized = False
        self._history_anchor_epoch = time.time()

    def initialize(self) -> None:
        if not self._initialized:
            seeds = self.seed_provider.list_servers() if self._seed_enabled else []
            self.store.initialize(seeds)
            self._initialized = True

    def list_servers(self) -> List[Server]:
        self.initialize()
        return self.store.list_servers()

    def get_server(self, server_id: str) -> Optional[Server]:
        self.initialize()
        return self.store.get_server(server_id)

    @staticmethod
    def _clean_input(data: ServerInput) -> dict:
        values = data.model_dump()
        for key in ("name", "host", "region", "provider", "operating_system", "cpu_model", "notes"):
            if key in values and isinstance(values[key], str):
                values[key] = values[key].strip()
        clean_tags = []
        seen = set()
        for tag in values["tags"]:
            tag = tag.strip()
            folded = tag.casefold()
            if tag and folded not in seen:
                clean_tags.append(tag)
                seen.add(folded)
        values["tags"] = clean_tags
        return values

    @staticmethod
    def _name_key(value: str) -> str:
        decomposed = unicodedata.normalize("NFKD", value).casefold()
        return "".join(char for char in decomposed if not unicodedata.combining(char))

    def _assert_unique(self, name: str, host: str, excluding_id: Optional[str] = None) -> None:
        # SQLite NOCASE and MySQL's default utf8mb4 collation differ for Unicode.
        # Apply one provider-level comparison rule before the database constraints
        # provide the final race-safe guard.
        name_key = self._name_key(name)
        host_key = host.casefold()
        for existing in self.store.list_servers():
            if existing.id == excluding_id:
                continue
            if self._name_key(existing.name) == name_key or existing.host.casefold() == host_key:
                raise DuplicateServerError

    def create_server(self, data: ServerInput) -> Server:
        self.initialize()
        values = self._clean_input(data)
        self._assert_unique(values["name"], values["host"])
        now = datetime.now(timezone.utc)
        server = Server(
            id="vps-{}".format(uuid.uuid4().hex[:12]),
            name=values["name"],
            host=values["host"],
            region="",
            provider="",
            operating_system="",
            cpu_model="",
            cpu_cores=0,
            created_at=now,
            updated_at=now,
            notes=values["notes"],
            status="unknown",
            uptime="—",
            tags=values["tags"],
            metrics=Metrics(
                cpu_percent=0.0,
                memory_used_gb=0.0,
                memory_total_gb=0.0,
                disk_used_gb=0.0,
                disk_total_gb=0.0,
                network_upload_mb_s=0.0,
                network_download_mb_s=0.0,
                collected_at=now,
            ),
        )
        return self.store.insert_server(server)

    def update_server(self, server_id: str, data: ServerInput) -> Optional[Server]:
        self.initialize()
        current = self.store.get_server(server_id)
        if current is None:
            return None
        values = self._clean_input(data)
        self._assert_unique(values["name"], values["host"], excluding_id=server_id)
        now = datetime.now(timezone.utc)
        updated = current.model_copy(update={
            "name": values["name"],
            "host": values["host"],
            "region": values["region"],
            "provider": values["provider"],
            "updated_at": now,
            "notes": values["notes"],
            "tags": values["tags"],
        })
        return self.store.update_server(updated)

    def delete_server(self, server_id: str) -> bool:
        self.initialize()
        return self.store.delete_server(server_id)

    def get_metadata(self, key: str) -> Optional[str]:
        self.initialize()
        return self.store.get_metadata(key)

    def set_metadata(self, key: str, value: str) -> None:
        self.initialize()
        self.store.set_metadata(key, value)

    def issue_agent_token(self, server_id: str) -> Optional[str]:
        self.initialize()
        if self.store.get_server(server_id) is None:
            return None
        token = secrets.token_urlsafe(32)
        self.store.set_metadata(
            "agent:" + server_id,
            json.dumps({"token_hash": hashlib.sha256(token.encode()).hexdigest(), "version": "1"}),
        )
        return token

    def _agent_authorized(self, server_id: str, token: str) -> bool:
        record = self.store.get_metadata("agent:" + server_id)
        if not record:
            return False
        try:
            expected = json.loads(record)["token_hash"]
        except (ValueError, KeyError, TypeError):
            return False
        actual = hashlib.sha256(token.encode()).hexdigest()
        return secrets.compare_digest(actual, expected)

    @staticmethod
    def _needs_location_lookup(value: Optional[str]) -> bool:
        normalized = (value or "").strip()
        return normalized in ("", "未知", "等待 Agent 探测", "等待 Agent 上报")

    @staticmethod
    def _location_string(value: Optional[str], fallback: str) -> str:
        if isinstance(value, str) and value.strip():
            return value
        return fallback

    def accept_agent_heartbeat(self, payload) -> Optional[datetime]:
        self.initialize()
        if not self._agent_authorized(payload.server_id, payload.token):
            return None
        current = self.store.get_server(payload.server_id)
        if current is None:
            return None
        region = self._location_string(current.region, "未知")
        provider = self._location_string(current.provider, "")
        if self._needs_location_lookup(region) or self._needs_location_lookup(provider):
            looked_up_region, looked_up_provider = self._lookup_location(current.host)
            if self._needs_location_lookup(region) and not self._needs_location_lookup(looked_up_region):
                region = looked_up_region.strip()
            if self._needs_location_lookup(provider) and not self._needs_location_lookup(looked_up_provider):
                provider = looked_up_provider.strip()
        now = datetime.now(timezone.utc)
        metrics = Metrics(
            cpu_percent=payload.cpu_percent,
            memory_used_gb=payload.memory_used_gb,
            memory_total_gb=payload.memory_total_gb,
            disk_used_gb=payload.disk_used_gb,
            disk_total_gb=payload.disk_total_gb,
            network_upload_mb_s=payload.network_upload_mb_s,
            network_download_mb_s=payload.network_download_mb_s,
            collected_at=now,
        )
        updated = current.model_copy(update={
            "region": self._location_string(region, "未知"),
            "provider": self._location_string(provider, ""),
            "operating_system": payload.operating_system,
            "cpu_model": payload.cpu_model,
            "cpu_cores": payload.cpu_cores,
            "status": "online",
            "uptime": payload.uptime,
            "updated_at": now,
            "metrics": metrics,
        })
        self.store.update_server(updated)
        self.store.insert_history(StoredMonitoringSample(
            server_id=payload.server_id, sampled_at=now, metrics=metrics, source="agent"
        ))
        self.store.set_metadata(
            "agent-status:" + payload.server_id,
            json.dumps({"last_seen": now.isoformat(), "version": payload.agent_version}),
        )
        return now

    @staticmethod
    def _lookup_location(host: str):
        """Best-effort public-IP lookup; heartbeat ingestion never depends on it."""
        try:
            address = ipaddress.ip_address(host)
            if address.is_private or address.is_loopback or address.is_reserved:
                return None, None
            url = "https://ipwho.is/{}".format(urllib.parse.quote(host, safe=""))
            request = urllib.request.Request(url, headers={"Accept": "application/json"})
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(request, timeout=3) as response:
                data = json.loads(response.read().decode("utf-8"))
            if not data.get("success", True):
                return None, None
            country = data.get("country") or ""
            city = data.get("city") or ""
            region = " · ".join(part for part in (country, city) if part) or "未知"
            organization = data.get("connection", {}).get("org") or data.get("connection", {}).get("isp")
            return region, organization or "未知"
        except Exception:
            return None, None

    def record_history(self, server_id: str, metrics: Metrics, source: str = "agent") -> bool:
        self.initialize()
        if self.store.get_server(server_id) is None:
            return False
        sampled_at = metrics.collected_at
        if sampled_at.tzinfo is None:
            sampled_at = sampled_at.replace(tzinfo=timezone.utc)
        else:
            sampled_at = sampled_at.astimezone(timezone.utc)
        normalized_metrics = metrics.model_copy(update={"collected_at": sampled_at})
        self.store.insert_history(StoredMonitoringSample(
            server_id=server_id,
            sampled_at=sampled_at,
            metrics=normalized_metrics,
            source=source,
        ))
        return True

    def get_history(self, server_id: str, range_key: str) -> Optional[HistoryResponse]:
        if self.get_server(server_id) is None:
            return None
        range_config = HISTORY_RANGES.get(range_key)
        if range_config is None:
            return None
        step_seconds, point_count = range_config
        end_epoch = time.time()
        start_epoch = end_epoch - step_seconds * (point_count - 1)
        start_at = datetime.fromtimestamp(start_epoch, timezone.utc)
        end_at = datetime.fromtimestamp(end_epoch, timezone.utc)
        stored = self.store.list_history(server_id, start_at, end_at)
        if not stored:
            if self._seed_enabled:
                return generate_history(server_id, range_key, self._history_anchor_epoch)
            return HistoryResponse(server_id=server_id, range=range_key, points=[])

        def percent(used: float, total: float) -> float:
            return round((used / total) * 100.0, 1) if total > 0 else 0.0

        return HistoryResponse(
            server_id=server_id,
            range=range_key,
            points=[
                HistoryPoint(
                    timestamp=sample.sampled_at,
                    cpu_percent=sample.metrics.cpu_percent,
                    memory_percent=percent(
                        sample.metrics.memory_used_gb, sample.metrics.memory_total_gb
                    ),
                    disk_percent=percent(
                        sample.metrics.disk_used_gb, sample.metrics.disk_total_gb
                    ),
                    network_upload_mb_s=sample.metrics.network_upload_mb_s,
                    network_download_mb_s=sample.metrics.network_download_mb_s,
                )
                for sample in stored
            ],
        )
