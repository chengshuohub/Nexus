"""Shared application behavior for persistent VPS data providers."""

import hashlib
import ipaddress
import json
import os
import secrets
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from backend.app.db import DuplicateServerError
from backend.app.providers.base import ServerStore, StoredMonitoringSample, VpsProvider
from backend.app.providers.history import HISTORY_RANGES, generate_history
from backend.app.providers.mock import MockVpsProvider
from backend.app.schemas import HistoryPoint, HistoryResponse, Metrics, Server, ServerInput


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "") or default)
    except ValueError:
        return default


class PersistentVpsProvider(VpsProvider):
    """Apply identical IDs, normalization, history mapping, and CRUD semantics."""

    def __init__(
        self,
        store: ServerStore,
        seed_provider: Optional[MockVpsProvider] = None,
    ) -> None:
        self.store = store
        self.seed_provider = seed_provider
        self._seed_enabled = seed_provider is not None
        self._seed_ids = (
            {server.id for server in seed_provider.list_servers()} if seed_provider else set()
        )
        self._initialized = False
        self._history_anchor_epoch = time.time()
        # Serializes read-modify-write cycles (heartbeat vs. edit) within this
        # process; run a single worker so the lock actually covers all writers.
        self._lock = threading.RLock()
        self._last_prune_epoch = 0.0
        self.offline_after_seconds = max(30, _env_int("VPS_PANEL_OFFLINE_AFTER_SECONDS", 180))
        self.history_retention_days = max(1, _env_int("VPS_PANEL_HISTORY_RETENTION_DAYS", 30))

    def initialize(self) -> None:
        if not self._initialized:
            seeds = self.seed_provider.list_servers() if self.seed_provider else []
            self.store.initialize(seeds)
            self._initialized = True

    def _with_effective_status(self, server: Server) -> Server:
        """A server whose Agent stopped reporting is offline, whatever was stored."""
        if server.status != "online":
            return server
        collected = server.metrics.collected_at
        if collected.tzinfo is None:
            collected = collected.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - collected).total_seconds()
        if age > self.offline_after_seconds:
            return server.model_copy(update={"status": "offline"})
        return server

    def _with_agent_info(self, server: Server) -> Server:
        updates = {}
        raw = self.store.get_metadata("agent-info:" + server.id)
        if raw:
            try:
                updates["agent_info"] = json.loads(raw)
            except ValueError:
                pass
        billing = self.store.get_metadata("billing:" + server.id)
        if billing:
            try:
                data = json.loads(billing)
                updates["expires_at"] = data.get("expires_at", "")
                updates["price"] = data.get("price", "")
                updates["monthly_quota_gb"] = float(data.get("monthly_quota_gb") or 0)
            except ValueError:
                pass
        return server.model_copy(update=updates) if updates else server

    def _save_billing(self, server_id: str, values: dict) -> None:
        self.store.set_metadata("billing:" + server_id, json.dumps({
            "expires_at": values.get("expires_at", ""),
            "price": values.get("price", ""),
            "monthly_quota_gb": float(values.get("monthly_quota_gb") or 0),
        }))

    # -- audit log ---------------------------------------------------------
    def audit(self, actor: str, action: str, target: str = "") -> None:
        try:
            self.initialize()
            raw = self.store.get_metadata("audit-log")
            entries = json.loads(raw) if raw else []
        except Exception:
            entries = []
        entries.append({
            "at": datetime.now(timezone.utc).isoformat(),
            "actor": actor or "system", "action": action, "target": target,
        })
        try:
            self.store.set_metadata("audit-log", json.dumps(entries[-500:]))
        except Exception:
            pass

    # -- agent upgrade requests -------------------------------------------
    def request_agent_upgrade(self, server_id: str) -> bool:
        """Queue a forced self-update, delivered on the next heartbeat."""
        self.initialize()
        if self.store.get_server(server_id) is None:
            return False
        self.store.set_metadata("agent-upgrade:" + server_id, "1")
        return True

    def consume_agent_upgrade(self, server_id: str) -> bool:
        """Return and clear any queued forced-update flag for this server."""
        self.initialize()
        key = "agent-upgrade:" + server_id
        if self.store.get_metadata(key):
            self.store.set_metadata(key, "")
            return True
        return False

    def queue_alert(self, text: str) -> None:
        try:
            self.initialize()
            raw = self.store.get_metadata("alert-pending")
            queue = json.loads(raw) if raw else []
        except Exception:
            queue = []
        queue.append({"at": datetime.now(timezone.utc).isoformat(), "text": text})
        try:
            self.store.set_metadata("alert-pending", json.dumps(queue[-100:]))
        except Exception:
            pass

    def pull_alerts(self) -> list:
        self.initialize()
        raw = self.store.get_metadata("alert-pending")
        try:
            queue = json.loads(raw) if raw else []
        except ValueError:
            queue = []
        if queue:
            self.store.set_metadata("alert-pending", "[]")
        return queue

    def audit_log(self) -> list:
        self.initialize()
        raw = self.store.get_metadata("audit-log")
        try:
            return list(reversed(json.loads(raw))) if raw else []
        except ValueError:
            return []

    def aggregate_trend(self, range_key: str = "24h") -> list:
        """Average CPU and total network rate across all servers per bucket."""
        self.initialize()
        step_seconds, point_count = HISTORY_RANGES.get(range_key, HISTORY_RANGES["24h"])
        end_epoch = time.time()
        start_epoch = end_epoch - step_seconds * (point_count - 1)
        start_at = datetime.fromtimestamp(start_epoch, timezone.utc)
        end_at = datetime.fromtimestamp(end_epoch, timezone.utc)
        buckets = {}
        for server in self.store.list_servers():
            for sample in self.store.list_history(server.id, start_at, end_at):
                bucket = int((sample.sampled_at.timestamp() - start_epoch) // step_seconds)
                bucket = max(0, min(point_count - 1, bucket))
                entry = buckets.setdefault(bucket, {"cpu": [], "down": 0.0, "up": 0.0, "n": 0})
                entry["cpu"].append(sample.metrics.cpu_percent)
                entry["down"] += sample.metrics.network_download_mb_s
                entry["up"] += sample.metrics.network_upload_mb_s
                entry["n"] += 1
        points = []
        for bucket in sorted(buckets):
            entry = buckets[bucket]
            points.append({
                "timestamp": datetime.fromtimestamp(
                    start_epoch + bucket * step_seconds, timezone.utc).isoformat(),
                "cpu_percent": round(sum(entry["cpu"]) / len(entry["cpu"]), 1),
                "network_download_mb_s": round(entry["down"] / max(1, entry["n"]), 3),
                "network_upload_mb_s": round(entry["up"] / max(1, entry["n"]), 3),
            })
        return points

    def list_servers(self) -> List[Server]:
        self.initialize()
        servers = [
            self._with_agent_info(self._with_effective_status(server))
            for server in self.store.list_servers()
        ]
        raw = self.store.get_metadata("sort-order")
        if raw:
            try:
                order = json.loads(raw)
            except ValueError:
                order = []
            if isinstance(order, list) and order:
                rank = {sid: i for i, sid in enumerate(order)}
                # Stable sort: unranked (new) servers keep original order at end.
                servers.sort(key=lambda s: rank.get(s.id, len(rank)))
        return servers

    def set_server_order(self, ids) -> list:
        """Persist drag-and-drop order; unknown/duplicate ids are dropped."""
        with self._lock:
            self.initialize()
            known = {s.id for s in self.store.list_servers()}
            seen = set()
            order = []
            for sid in ids or []:
                if sid in known and sid not in seen:
                    seen.add(sid)
                    order.append(sid)
            self.store.set_metadata("sort-order", json.dumps(order))
            return order

    def get_server(self, server_id: str) -> Optional[Server]:
        self.initialize()
        server = self.store.get_server(server_id)
        if server is None:
            return None
        return self._with_agent_info(self._with_effective_status(server))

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
        with self._lock:
            self.initialize()
            values = self._clean_input(data)
            self._assert_unique(values["name"], values["host"])
            now = datetime.now(timezone.utc)
            server = Server(
                id="vps-{}".format(uuid.uuid4().hex[:12]),
                name=values["name"],
                host=values["host"],
                region=values["region"],
                provider=values["provider"],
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
            created = self.store.insert_server(server)
            self._save_billing(created.id, values)
            return self._with_agent_info(created)

    def create_server_with_token(self, data: ServerInput) -> Tuple[Server, str]:
        """Create a server and its Agent token, rolling back if token issue fails."""
        with self._lock:
            server = self.create_server(data)
            try:
                token = self.issue_agent_token(server.id)
            except Exception:
                self.store.delete_server(server.id)
                raise
            if not token:
                self.store.delete_server(server.id)
                raise RuntimeError("Agent token service unavailable")
            return server, token

    def update_server(self, server_id: str, data: ServerInput) -> Optional[Server]:
        with self._lock:
            self.initialize()
            current = self.store.get_server(server_id)
            if current is None:
                return None
            values = self._clean_input(data)
            # host / region / provider are identity fields: not editable
            values["host"] = current.host
            values["region"] = current.region
            values["provider"] = current.provider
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
            result = self.store.update_server(updated)
            if result is not None:
                self._save_billing(server_id, values)
                return self._with_agent_info(self._with_effective_status(result))
            return None

    def delete_server(self, server_id: str) -> bool:
        with self._lock:
            self.initialize()
            deleted = self.store.delete_server(server_id)
            if deleted:
                for prefix in ("agent:", "agent-status:", "geoip:"):
                    self.store.delete_metadata(prefix + server_id)
            return deleted

    def get_metadata(self, key: str) -> Optional[str]:
        self.initialize()
        return self.store.get_metadata(key)

    def set_metadata(self, key: str, value: str) -> None:
        self.initialize()
        self.store.set_metadata(key, value)

    def issue_agent_token(self, server_id: str) -> Optional[str]:
        """Issue (or rotate) the Agent token; any previous token stops working."""
        with self._lock:
            self.initialize()
            server = self.store.get_server(server_id)
            if server is None:
                return None
            token = secrets.token_urlsafe(32)
            self.store.set_metadata(
                "agent:" + server_id,
                json.dumps({"token_hash": hashlib.sha256(token.encode()).hexdigest(), "version": "1"}),
            )
            if server.status == "online":
                # Old token is dead: the Agent can no longer report, so the
                # server is offline right now, not after the stale timeout.
                self.store.update_server(server.model_copy(update={"status": "offline"}))
            return token

    def revoke_agent_token(self, server_id: str) -> bool:
        with self._lock:
            self.initialize()
            server = self.store.get_server(server_id)
            if server is None:
                return False
            self.store.delete_metadata("agent:" + server_id)
            if server.status == "online":
                self.store.update_server(server.model_copy(update={"status": "offline"}))
            return True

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
        with self._lock:
            self.initialize()
            if not self._agent_authorized(payload.server_id, payload.token):
                return None
            current = self.store.get_server(payload.server_id)
            if current is None:
                return None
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
                load1=float(payload.info.get("load1") or 0.0),
            )
            updated = current.model_copy(update={
                "region": self._location_string(current.region, "未知"),
                "provider": self._location_string(current.provider, ""),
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
            if payload.info:
                self._record_daily_traffic(payload.server_id, payload.info, now)
                self.store.set_metadata(
                    "agent-info:" + payload.server_id,
                    json.dumps(payload.info)[:8000],
                )
            self.store.set_metadata(
                "agent-status:" + payload.server_id,
                json.dumps({"last_seen": now.isoformat(), "version": payload.agent_version}),
            )
            self._maybe_prune_history(now)
            self._maybe_lookup_location_async(updated)
            return now

    def _record_daily_traffic(self, server_id: str, info: dict, now: datetime) -> None:
        """Keep the latest cumulative rx/tx counter per day for monthly sums."""
        try:
            rx = float(info.get("network_rx_gb") or 0.0)
            tx = float(info.get("network_tx_gb") or 0.0)
        except (TypeError, ValueError):
            return
        if rx <= 0 and tx <= 0:
            return
        key = "traffic-daily:" + server_id
        raw = self.store.get_metadata(key)
        try:
            days = json.loads(raw) if raw else {}
        except ValueError:
            days = {}
        today = now.date().isoformat()
        existing = days.get(today) or {}
        days[today] = {
            "rx": rx, "tx": tx,
            "rx0": existing.get("rx0", rx), "tx0": existing.get("tx0", tx),
        }
        for old in sorted(days)[:-400]:
            del days[old]
        self.store.set_metadata(key, json.dumps(days))

    def monthly_traffic(self, server_id: str) -> Optional[list]:
        """Monthly download/upload GB from daily cumulative counters.

        Each day contributes the counter increase since the previous recorded
        day; a counter reset (reboot) counts from zero for that day.
        """
        self.initialize()
        if self.store.get_server(server_id) is None:
            return None
        raw = self.store.get_metadata("traffic-daily:" + server_id)
        try:
            days = json.loads(raw) if raw else {}
        except ValueError:
            days = {}
        months = {}
        for day in sorted(days):
            current = days[day]
            month = day[:7]
            entry = months.setdefault(month, {"month": month, "download_gb": 0.0, "upload_gb": 0.0})
            # Intraday increase since the day's first heartbeat, so the
            # current month shows data from day one.
            rx0 = current.get("rx0", current["rx"])
            tx0 = current.get("tx0", current["tx"])
            entry["download_gb"] += max(0.0, current["rx"] - rx0) \
                if current["rx"] >= rx0 else current["rx"]
            entry["upload_gb"] += max(0.0, current["tx"] - tx0) \
                if current["tx"] >= tx0 else current["tx"]
        result = [months[m] for m in sorted(months)][-12:]
        for entry in result:
            entry["download_gb"] = round(entry["download_gb"], 3)
            entry["upload_gb"] = round(entry["upload_gb"], 3)
        return result

    def _maybe_prune_history(self, now: datetime) -> None:
        if time.time() - self._last_prune_epoch < 3600:
            return
        self._last_prune_epoch = time.time()
        try:
            self.store.prune_history(now - timedelta(days=self.history_retention_days))
        except Exception:
            pass  # Retention is best-effort; never fail a heartbeat over it.

    def _maybe_lookup_location_async(self, server: Server) -> None:
        """Fill region/provider from GeoIP in the background, at most daily.

        Heartbeat ingestion must never wait on a third-party lookup, and a
        failed lookup must not retry on every heartbeat.
        """
        if os.environ.get("VPS_PANEL_GEOIP", "1").strip().lower() in ("0", "false", "no"):
            return
        if not (self._needs_location_lookup(server.region)
                or self._needs_location_lookup(server.provider)):
            return
        try:
            address = ipaddress.ip_address(server.host)
        except ValueError:
            return
        if address.is_private or address.is_loopback or address.is_reserved:
            return
        last_attempt = self.store.get_metadata("geoip:" + server.id)
        if last_attempt:
            try:
                attempted_at = datetime.fromisoformat(last_attempt)
                if (datetime.now(timezone.utc) - attempted_at) < timedelta(days=1):
                    return
            except ValueError:
                pass
        self.store.set_metadata("geoip:" + server.id, datetime.now(timezone.utc).isoformat())
        thread = threading.Thread(
            target=self._lookup_and_store_location, args=(server.id, server.host), daemon=True
        )
        thread.start()

    def _lookup_and_store_location(self, server_id: str, host: str) -> None:
        region, provider = self._lookup_location(host)
        if region is None and provider is None:
            return
        with self._lock:
            current = self.store.get_server(server_id)
            if current is None or current.host != host:
                return
            updates = {}
            if self._needs_location_lookup(current.region) and not self._needs_location_lookup(region):
                updates["region"] = region.strip()
            if self._needs_location_lookup(current.provider) and not self._needs_location_lookup(provider):
                updates["provider"] = provider.strip()
            if updates:
                self.store.update_server(current.model_copy(update=updates))

    @staticmethod
    def _lookup_location(host: str):
        """Best-effort public-IP lookup via ipwho.is; returns (region, provider)."""
        try:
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
            connection = data.get("connection") or {}
            organization = connection.get("org") or connection.get("isp")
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
            # Simulated trends are only for demo seed servers, never presented
            # as real data for a server whose Agent has not reported yet.
            if server_id in self._seed_ids:
                return generate_history(server_id, range_key, self._history_anchor_epoch)
            return HistoryResponse(server_id=server_id, range=range_key, points=[], source="empty")

        def percent(used: float, total: float) -> float:
            return round((used / total) * 100.0, 1) if total > 0 else 0.0

        # Downsample into fixed buckets so a 7d range returns ~169 averaged
        # points instead of every 30-second sample.
        buckets = {}
        for sample in stored:
            epoch = sample.sampled_at.timestamp()
            bucket = int((epoch - start_epoch) // step_seconds)
            bucket = max(0, min(point_count - 1, bucket))
            buckets.setdefault(bucket, []).append(sample)

        points = []
        for bucket in sorted(buckets):
            samples = buckets[bucket]
            count = len(samples)
            points.append(HistoryPoint(
                timestamp=datetime.fromtimestamp(start_epoch + bucket * step_seconds, timezone.utc),
                cpu_percent=round(sum(s.metrics.cpu_percent for s in samples) / count, 1),
                memory_percent=round(sum(
                    percent(s.metrics.memory_used_gb, s.metrics.memory_total_gb) for s in samples
                ) / count, 1),
                disk_percent=round(sum(
                    percent(s.metrics.disk_used_gb, s.metrics.disk_total_gb) for s in samples
                ) / count, 1),
                network_upload_mb_s=round(
                    sum(s.metrics.network_upload_mb_s for s in samples) / count, 3),
                network_download_mb_s=round(
                    sum(s.metrics.network_download_mb_s for s in samples) / count, 3),
                memory_used_gb=round(
                    sum(s.metrics.memory_used_gb for s in samples) / count, 3),
                load1=round(sum(s.metrics.load1 for s in samples) / count, 2),
            ))
        return HistoryResponse(server_id=server_id, range=range_key, points=points, source="agent")


    # -- service monitors (HTTP/TCP probes) --------------------------------
    def _monitors(self) -> list:
        raw = self.store.get_metadata("monitors")
        try:
            return json.loads(raw) if raw else []
        except ValueError:
            return []

    def list_monitors(self) -> list:
        self.initialize()
        result = []
        for entry in self._monitors():
            item = dict(entry)
            history = [bool(x) for x in (entry.get("history") or [])][-100:]
            item["uptime_percent"] = (
                round(100.0 * sum(history) / len(history), 1) if history else None)
            result.append(item)
        return result

    def create_monitor(self, name: str, type_: str, target: str, interval_minutes: int) -> dict:
        with self._lock:
            self.initialize()
            entry = {
                "id": uuid.uuid4().hex[:12],
                "name": name.strip()[:100],
                "type": type_,
                "target": target.strip()[:500],
                "interval_minutes": int(interval_minutes),
                "status": "unknown",
                "latency_ms": 0,
                "last_checked_at": "",
                "last_error": "",
                "history": [],
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            monitors = self._monitors()
            monitors.append(entry)
            self.store.set_metadata("monitors", json.dumps(monitors[-100:]))
            return entry

    def delete_monitor(self, monitor_id: str) -> bool:
        with self._lock:
            self.initialize()
            monitors = self._monitors()
            kept = [m for m in monitors if m.get("id") != monitor_id]
            if len(kept) == len(monitors):
                return False
            self.store.set_metadata("monitors", json.dumps(kept))
            return True

    def record_monitor_result(self, monitor_id: str, ok: bool,
                              latency_ms: float, error: str = "") -> None:
        with self._lock:
            self.initialize()
            monitors = self._monitors()
            for entry in monitors:
                if entry.get("id") == monitor_id:
                    entry["status"] = "up" if ok else "down"
                    entry["latency_ms"] = round(float(latency_ms or 0), 1)
                    entry["last_checked_at"] = datetime.now(timezone.utc).isoformat()
                    entry["last_error"] = "" if ok else str(error)[:200]
                    history = [bool(x) for x in (entry.get("history") or [])]
                    history.append(bool(ok))
                    entry["history"] = history[-100:]
            self.store.set_metadata("monitors", json.dumps(monitors))

    # -- ping checks (dead man's switch) -----------------------------------
    def _ping_checks(self) -> list:
        raw = self.store.get_metadata("ping-checks")
        try:
            return json.loads(raw) if raw else []
        except ValueError:
            return []

    @staticmethod
    def _ping_check_status(entry: dict, now: datetime) -> str:
        period = timedelta(minutes=int(entry.get("period_minutes") or 60))
        reference = entry.get("last_ping_at") or entry.get("created_at") or ""
        try:
            seen = datetime.fromisoformat(reference)
            if seen.tzinfo is None:
                seen = seen.replace(tzinfo=timezone.utc)
        except ValueError:
            return "waiting"
        if now - seen > period:
            return "overdue"
        return "ok" if entry.get("last_ping_at") else "waiting"

    def list_ping_checks(self) -> list:
        self.initialize()
        now = datetime.now(timezone.utc)
        result = []
        for entry in self._ping_checks():
            item = dict(entry)
            item["status"] = self._ping_check_status(entry, now)
            item["ping_path"] = "/api/ping/" + entry.get("token", "")
            result.append(item)
        return result

    def create_ping_check(self, name: str, period_minutes: int) -> dict:
        with self._lock:
            self.initialize()
            entry = {
                "id": uuid.uuid4().hex[:12],
                "name": name.strip()[:100],
                "period_minutes": int(period_minutes),
                "token": secrets.token_urlsafe(24),
                "last_ping_at": "",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            checks = self._ping_checks()
            checks.append(entry)
            self.store.set_metadata("ping-checks", json.dumps(checks[-100:]))
            return {**entry, "status": "waiting",
                    "ping_path": "/api/ping/" + entry["token"]}

    def delete_ping_check(self, check_id: str) -> bool:
        with self._lock:
            self.initialize()
            checks = self._ping_checks()
            kept = [c for c in checks if c.get("id") != check_id]
            if len(kept) == len(checks):
                return False
            self.store.set_metadata("ping-checks", json.dumps(kept))
            return True

    def ping_check(self, token: str):
        """Record a heartbeat ping; returns the check or None if unknown."""
        with self._lock:
            self.initialize()
            checks = self._ping_checks()
            for entry in checks:
                if secrets.compare_digest(entry.get("token", ""), token):
                    entry["last_ping_at"] = datetime.now(timezone.utc).isoformat()
                    self.store.set_metadata("ping-checks", json.dumps(checks))
                    return {**entry, "status": "ok",
                            "ping_path": "/api/ping/" + entry["token"]}
            return None

    # -- users / auth -------------------------------------------------------
    def auth_enabled(self) -> bool:
        """Auth is enforced once any user exists (admin is seeded from env)."""
        self.initialize()
        try:
            return self.store.count_users() > 0
        except Exception:
            return False

    def seed_admin_from_env(self) -> None:
        """Create the bootstrap admin from VPS_PANEL_ADMIN_PASSWORD /
        VPS_PANEL_PASSWORD if that user does not exist yet."""
        password = os.environ.get("VPS_PANEL_ADMIN_PASSWORD") or os.environ.get(
            "VPS_PANEL_PASSWORD", ""
        )
        if not password:
            return
        username = os.environ.get("VPS_PANEL_ADMIN_USERNAME", "admin").strip() or "admin"
        self.initialize()
        # Only bootstrap when no admin exists at all; otherwise a deleted
        # seed account would be recreated on every restart.
        if not self.has_admin() and self.store.get_user_by_username(username) is None:
            from backend.app.auth import hash_password

            self.store.create_user(username, hash_password(password), "admin")

    def seed_demo_mode(self) -> bool:
        """VPS_PANEL_DEMO=1: demo viewer account + 3 simulated servers.

        Idempotent and only ever called when demo mode is explicitly on,
        so production deployments are unaffected. Demo server metrics are
        refreshed on each call so online demo servers stay online.
        """
        if os.environ.get("VPS_PANEL_DEMO", "").strip().lower() not in ("1", "true", "yes"):
            return False
        from backend.app.auth import hash_password

        with self._lock:
            self.initialize()
            if self.store.get_user_by_username("demo") is None:
                self.store.create_user("demo", hash_password("demo1234"), "viewer")
            existing = {s.id for s in self.store.list_servers()}
            names = {s.name.lower() for s in self.store.list_servers()}
            hosts = {s.host.lower() for s in self.store.list_servers()}
            for server in MockVpsProvider().list_servers():
                self._seed_ids.add(server.id)
                if server.id in existing:
                    self.store.update_server(server)
                elif server.name.lower() not in names and server.host.lower() not in hosts:
                    self.store.insert_server(server)
            self._seed_enabled = True
        return True

    def has_admin(self) -> bool:
        self.initialize()
        try:
            return any(u["role"] == "admin" for u in self.store.list_users())
        except Exception:
            return False

    def register_user(self, username: str, password: str):
        """Register a new user. When the database has no admin yet, this
        registration creates the owner/admin account (first-run setup);
        afterwards every self-registered account is a viewer."""
        from backend.app.auth import hash_password

        with self._lock:
            self.initialize()
            role = "viewer" if self.has_admin() else "admin"
            return self.store.create_user(username, hash_password(password), role)

    def admin_create_user(self, username: str, password: str):
        """Admin creates an account for someone else: always viewer-only."""
        from backend.app.auth import hash_password

        with self._lock:
            self.initialize()
            return self.store.create_user(username, hash_password(password), "viewer")

    def authenticate_user(self, username: str, password: str):
        from backend.app.auth import verify_password

        self.initialize()
        user = self.store.get_user_by_username(username)
        if user is None or not verify_password(password, user["password_hash"]):
            return None
        return user

    def list_users(self) -> list:
        self.initialize()
        return self.store.list_users()

    def get_user_by_id(self, user_id: int):
        self.initialize()
        return self.store.get_user_by_id(user_id)

    def set_user_role(self, user_id: int, role: str) -> bool:
        with self._lock:
            self.initialize()
            return self.store.set_user_role(user_id, role)

    def set_user_password(self, user_id: int, password: str) -> bool:
        from backend.app.auth import hash_password

        with self._lock:
            self.initialize()
            return self.store.set_user_password(user_id, hash_password(password))

    def delete_user(self, user_id: int) -> bool:
        with self._lock:
            self.initialize()
            deleted = self.store.delete_user(user_id)
            if deleted:
                self.store.delete_metadata("totp:{}".format(user_id))
                self.store.delete_metadata("totp-pending:{}".format(user_id))
            return deleted

    # -- TOTP two-factor (secret kept in app_metadata, no schema change) ----
    def totp_secret(self, user_id: int) -> Optional[str]:
        self.initialize()
        return self.store.get_metadata("totp:{}".format(user_id)) or None

    def totp_pending_secret(self, user_id: int) -> Optional[str]:
        self.initialize()
        return self.store.get_metadata("totp-pending:{}".format(user_id)) or None

    def set_totp_pending(self, user_id: int, secret: str) -> None:
        with self._lock:
            self.initialize()
            self.store.set_metadata("totp-pending:{}".format(user_id), secret)

    def enable_totp(self, user_id: int) -> bool:
        """Promote the pending secret to active; caller verified a code."""
        with self._lock:
            self.initialize()
            secret = self.store.get_metadata("totp-pending:{}".format(user_id))
            if not secret:
                return False
            self.store.set_metadata("totp:{}".format(user_id), secret)
            self.store.delete_metadata("totp-pending:{}".format(user_id))
            return True

    def disable_totp(self, user_id: int) -> None:
        with self._lock:
            self.initialize()
            self.store.delete_metadata("totp:{}".format(user_id))
            self.store.delete_metadata("totp-pending:{}".format(user_id))

    # -- read-only API tokens (hash only, shown once at creation) -----------
    API_TOKEN_PREFIX = "nexus_api_"

    def _api_tokens(self) -> list:
        raw = self.store.get_metadata("api-tokens")
        try:
            return json.loads(raw) if raw else []
        except ValueError:
            return []

    def create_api_token(self, name: str, created_by: str):
        with self._lock:
            self.initialize()
            token = self.API_TOKEN_PREFIX + secrets.token_urlsafe(32)
            entry = {
                "id": uuid.uuid4().hex[:12],
                "name": name.strip()[:64] or "API Token",
                "token_hash": hashlib.sha256(token.encode()).hexdigest(),
                "created_by": created_by,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "last_used_at": "",
            }
            tokens = self._api_tokens()
            tokens.append(entry)
            self.store.set_metadata("api-tokens", json.dumps(tokens[-50:]))
            return entry, token

    def list_api_tokens(self) -> list:
        self.initialize()
        return [
            {k: v for k, v in entry.items() if k != "token_hash"}
            for entry in reversed(self._api_tokens())
        ]

    def revoke_api_token(self, token_id: str) -> bool:
        with self._lock:
            self.initialize()
            tokens = self._api_tokens()
            kept = [e for e in tokens if e.get("id") != token_id]
            if len(kept) == len(tokens):
                return False
            self.store.set_metadata("api-tokens", json.dumps(kept))
            return True

    def verify_api_token(self, token: str):
        """Return the token entry (without hash) or None; stamps last use."""
        if not token.startswith(self.API_TOKEN_PREFIX):
            return None
        self.initialize()
        digest = hashlib.sha256(token.encode()).hexdigest()
        with self._lock:
            tokens = self._api_tokens()
            for entry in tokens:
                if secrets.compare_digest(entry.get("token_hash", ""), digest):
                    entry["last_used_at"] = datetime.now(timezone.utc).isoformat()
                    self.store.set_metadata("api-tokens", json.dumps(tokens))
                    return {k: v for k, v in entry.items() if k != "token_hash"}
        return None
