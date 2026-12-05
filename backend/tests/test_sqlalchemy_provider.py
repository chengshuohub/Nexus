"""SQLAlchemy provider behavior on an isolated temporary SQLite database."""

from datetime import datetime, timezone

import pytest

pytest.importorskip("sqlalchemy")

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from backend.app.db import DuplicateServerError
from backend.app.models import Base
from backend.app.providers.sqlalchemy import SQLAlchemyServerProvider
from backend.app.schemas import Metrics, Server


def sample_server(server_id: str = "stable-id", name: str = "server-one", host: str = "192.0.2.10") -> Server:
    now = datetime.now(timezone.utc)
    return Server(
        id=server_id, name=name, host=host, region="test", provider="test",
        operating_system="Linux", cpu_model="Test CPU", cpu_cores=2,
        created_at=now, updated_at=now, notes="", status="unknown", uptime="—", tags=["test"],
        metrics=Metrics(
            cpu_percent=0, memory_used_gb=0, memory_total_gb=4,
            disk_used_gb=0, disk_total_gb=20, network_upload_mb_s=0,
            network_download_mb_s=0, collected_at=now,
        ),
    )


@pytest.fixture
def provider(tmp_path):
    engine = create_engine("sqlite:///{}".format(tmp_path / "provider.sqlite3"))
    event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    yield SQLAlchemyServerProvider(sessionmaker(bind=engine, expire_on_commit=False))
    engine.dispose()


def test_crud_round_trip_preserves_schema_fields_and_id(provider) -> None:
    original = sample_server()
    assert provider.insert_server(original).id == "stable-id"
    loaded = provider.get_server("stable-id")
    assert loaded is not None
    assert loaded.tags == ["test"]
    assert loaded.metrics.memory_total_gb == 4

    changed = sample_server(name="renamed", host="192.0.2.11")
    changed = changed.model_copy(update={"id": "stable-id"})
    assert provider.update_server(changed).id == "stable-id"
    assert provider.get_server("stable-id").name == "renamed"
    assert provider.delete_server("stable-id") is True
    assert provider.get_server("stable-id") is None


def test_unique_conflict_maps_to_existing_domain_error(provider) -> None:
    provider.insert_server(sample_server())
    with pytest.raises(DuplicateServerError):
        provider.insert_server(sample_server(server_id="another-id", name="server-two"))


def test_missing_record_operations_are_noops(provider) -> None:
    assert provider.get_server("missing") is None
    assert provider.update_server(sample_server(server_id="missing")) is None
    assert provider.delete_server("missing") is False
