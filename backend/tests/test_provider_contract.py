"""Shared persistence behavior, exercised only against temporary SQLite files."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from backend.app import database
from backend.app.db import DuplicateServerError, ServerDatabase
from backend.app.models import Base
from backend.app.providers.factory import PROVIDER_ENV, build_provider
from backend.app.providers.mock import MockVpsProvider
from backend.app.providers.sqlalchemy import SQLAlchemyVpsProvider
from backend.app.providers.sqlite import SQLiteVpsProvider
from backend.app.schemas import Metrics, ServerInput


class EmptyMockProvider(MockVpsProvider):
    def list_servers(self):
        return []


@pytest.fixture(params=["sqlite", "sqlalchemy"])
def provider(request, tmp_path):
    if request.param == "sqlite":
        instance = SQLiteVpsProvider(
            ServerDatabase(tmp_path / "sqlite-provider.sqlite3"),
            seed_provider=EmptyMockProvider(),
        )
        yield instance
        return

    engine = create_engine("sqlite:///{}".format(tmp_path / "orm-provider.sqlite3"))
    event.listen(
        engine,
        "connect",
        lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"),
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    yield SQLAlchemyVpsProvider(factory)
    engine.dispose()


def server_input(name: str, host: str) -> ServerInput:
    return ServerInput(
        name=name,
        host=host,
        region="test",
        provider="test provider",
        operating_system="Linux",
        cpu_model="test CPU",
        cpu_cores=2,
        memory_total_gb=8,
        disk_total_gb=100,
        notes="",
        tags=["test"],
    )


def test_provider_contract_crud_metadata_history_and_stable_order(provider) -> None:
    first = provider.create_server(server_input("server-z", "192.0.2.10"))
    second = provider.create_server(server_input("server-a", "192.0.2.11"))
    assert [server.name for server in provider.list_servers()] == ["server-z", "server-a"]

    changed = provider.update_server(first.id, server_input("server-renamed", "192.0.2.12"))
    assert changed is not None and changed.id == first.id
    assert [server.id for server in provider.list_servers()] == [first.id, second.id]
    assert provider.get_server(first.id).name == "server-renamed"

    with pytest.raises(DuplicateServerError):
        provider.create_server(server_input("server-a", "192.0.2.13"))
    with pytest.raises(DuplicateServerError):
        provider.create_server(server_input("SERVER-RENAMED", "192.0.2.14"))

    accented = provider.create_server(server_input("café", "192.0.2.15"))
    with pytest.raises(DuplicateServerError):
        provider.create_server(server_input("cafe", "192.0.2.16"))

    provider.set_metadata("contract-key", "contract-value")
    assert provider.get_metadata("contract-key") == "contract-value"
    assert provider.get_metadata("missing-key") is None

    now = datetime.now(timezone.utc)
    metrics = Metrics(
        cpu_percent=25,
        memory_used_gb=2,
        memory_total_gb=8,
        disk_used_gb=20,
        disk_total_gb=100,
        network_upload_mb_s=1.25,
        network_download_mb_s=2.5,
        collected_at=now,
    )
    assert provider.record_history(first.id, metrics, source="contract-test") is True
    history = provider.get_history(first.id, "1h")
    assert history is not None and len(history.points) == 1
    assert history.points[0].memory_percent == 25
    assert history.points[0].disk_percent == 20
    stored = provider.store.list_history(first.id, now, now)
    assert stored[0].source == "contract-test"

    assert provider.delete_server(first.id) is True
    assert [server.id for server in provider.list_servers()] == [second.id, accented.id]
    assert provider.store.list_history(first.id, now, now) == []
    assert provider.delete_server(first.id) is False


def test_provider_factory_defaults_to_sqlite_and_mysql_creation_is_lazy(
    monkeypatch, tmp_path
) -> None:
    monkeypatch.delenv(PROVIDER_ENV, raising=False)
    default_provider = build_provider(sqlite_path=tmp_path / "default.sqlite3")
    assert isinstance(default_provider, SQLiteVpsProvider)

    def unexpected_database_access():
        raise AssertionError("MySQL factory must not initialize a session or connect eagerly")

    monkeypatch.setattr(database, "get_session_factory", unexpected_database_access)
    mysql_provider = build_provider("mysql")
    assert isinstance(mysql_provider, SQLAlchemyVpsProvider)

    with pytest.raises(RuntimeError, match=PROVIDER_ENV):
        build_provider("unknown")
