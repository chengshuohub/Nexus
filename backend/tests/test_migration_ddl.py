"""Static MySQL DDL checks; these compile metadata without any DB connection."""

from sqlalchemy import UniqueConstraint
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateIndex, CreateTable

from backend.app.models import AppMetadataRecord, Base, MonitoringHistoryRecord, ServerRecord


def test_mysql_tables_use_innodb_utf8mb4_and_declared_column_types() -> None:
    dialect = mysql.dialect()
    tables = (ServerRecord.__table__, AppMetadataRecord.__table__, MonitoringHistoryRecord.__table__)

    for table in tables:
        ddl = str(CreateTable(table).compile(dialect=dialect))
        assert "ENGINE=InnoDB" in ddl
        assert "CHARSET=utf8mb4" in ddl

    server_ddl = str(CreateTable(ServerRecord.__table__).compile(dialect=dialect))
    history_ddl = str(CreateTable(MonitoringHistoryRecord.__table__).compile(dialect=dialect))
    assert "tags_json JSON NOT NULL" in server_ddl
    assert "sort_order INTEGER NOT NULL DEFAULT 0" in server_ddl
    assert server_ddl.count("DATETIME(6)") == 3
    assert "sampled_at DATETIME(6) NOT NULL" in history_ddl
    assert "ON DELETE CASCADE" in history_ddl


def test_mysql_indexes_and_uniqueness_compile() -> None:
    dialect = mysql.dialect()
    server_table = ServerRecord.__table__
    history_table = MonitoringHistoryRecord.__table__
    unique_sets = {
        tuple(constraint.columns.keys())
        for constraint in server_table.constraints
        if isinstance(constraint, UniqueConstraint)
    }
    assert ("name",) in unique_sets
    assert ("host",) in unique_sets

    index = next(index for index in history_table.indexes if index.name == "ix_monitoring_history_server_sampled")
    index_ddl = str(CreateIndex(index).compile(dialect=dialect))
    assert "server_id, sampled_at" in index_ddl

